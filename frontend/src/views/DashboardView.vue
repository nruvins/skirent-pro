<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import { http } from "../api/http";
import CategoryIcon from "../components/CategoryIcon.vue";
import { normalizeCategoryName } from "../data/equipmentDictionary";
import { isDemoClient, nonDemoClientIds } from "../utils/clientFilters";

interface Equipment {
  id: number;
  category_id: number;
  name: string;
  brand_model: string;
  size: string | null;
  rental_cost: string;
  current_status: "available" | "reserved" | "issued" | "maintenance";
}

interface Client {
  id: number;
  first_name: string;
  last_name: string;
}

interface Category {
  id: number;
  name: string;
}

interface RentalOrder {
  id: number;
  client_id: number;
  deposit_type?: "cash" | "passport" | "driver_license";
  start_time: string;
  expected_return_time: string;
  actual_return_time: string | null;
  total_amount: string;
  status: {
    status_name: string;
  };
  items: Array<{
    equipment_id: number;
    mock_item_name?: string;
  }>;
}

const loading = ref(false);
const error = ref("");
const equipment = ref<Equipment[]>([]);
const clients = ref<Client[]>([]);
const categories = ref<Category[]>([]);
const orders = ref<RentalOrder[]>([]);
const demoProfileBaselineClientIds = ref<Set<number>>(new Set());
const demoProfileCleanClientIds = ref<Set<number>>(new Set());
const demoProfileInitialized = ref(false);

const activeStatuses = new Set(["created", "confirmed", "issued", "overdue"]);
const msInDay = 1000 * 60 * 60 * 24;
const overdueRate = 0.1;
const PREVIOUS_MONTH_VARIATION_FACTORS = [0.78, 0.85, 0.92, 0.97, 1.04];
const PREVIOUS_MONTH_ADJUSTMENTS = [-26000, -15000, -7000, 9000, 21000];
const MONTH_LABELS_UA_SHORT = ["Січ", "Лют", "Бер", "Кві", "Тра", "Чер", "Лип", "Сер", "Вер", "Жов", "Лис", "Гру"];
const DEMO_PROFILE_BASELINE_KEY = "clients_profile_demo_baseline_ids_v4";
const DEMO_PROFILE_CLEAN_KEY = "clients_profile_clean_ids_v4";
const DEMO_PROFILE_INIT_KEY = "clients_profile_demo_initialized_v4";
const DEMO_ITEM_NAMES = [
  "Лижі Head",
  "Лижі Atomic",
  "Лижі Rossignol",
  "Лижі Salomon",
  "Сноуборд Burton",
  "Сноуборд Nitro",
  "Черевики Salomon",
  "Черевики Atomic",
  "Шолом Giro",
  "Шолом Smith",
  "Окуляри Oakley",
  "Палиці Leki"
];
const DEMO_STATUS_PATTERNS: string[][] = [
  ["returned", "returned", "returned"],
  ["returned", "canceled", "returned"],
  ["returned", "returned", "canceled", "returned"],
  ["canceled", "returned", "canceled"],
  ["returned", "returned", "returned", "returned"]
];

const visibleClients = computed(() =>
  clients.value
    .filter((client) => !isDemoClient(client))
    .slice()
    .sort((a, b) => a.id - b.id)
);

const visibleClientIds = computed(() => nonDemoClientIds(clients.value));

const realOrdersByClient = computed(() => {
  const map = new Map<number, RentalOrder[]>();
  for (const order of orders.value) {
    const list = map.get(order.client_id) ?? [];
    list.push(order);
    map.set(order.client_id, list);
  }
  return map;
});

const scenarioOrdersByClient = computed(() => {
  const map = new Map<number, RentalOrder[]>();
  for (const client of visibleClients.value) {
    if (!demoProfileBaselineClientIds.value.has(client.id) || demoProfileCleanClientIds.value.has(client.id)) {
      continue;
    }
    const realClientOrders = realOrdersByClient.value.get(client.id) ?? [];
    if (realClientOrders.length > 0) {
      continue;
    }
    map.set(client.id, buildScenarioOrders(client.id));
  }
  return map;
});

const visibleOrders = computed(() => {
  const merged: RentalOrder[] = [];
  for (const client of visibleClients.value) {
    const realClientOrders = realOrdersByClient.value.get(client.id) ?? [];
    if (realClientOrders.length > 0) {
      merged.push(...realClientOrders);
      continue;
    }
    merged.push(...(scenarioOrdersByClient.value.get(client.id) ?? []));
  }
  return merged.filter((order) => visibleClientIds.value.has(order.client_id));
});

const categoryById = computed(() => {
  const map = new Map<number, string>();
  for (const category of categories.value) {
    map.set(category.id, normalizeCategoryName(category.name) ?? category.name);
  }
  return map;
});

const equipmentById = computed(() => {
  const map = new Map<number, Equipment>();
  for (const item of equipment.value) {
    map.set(item.id, item);
  }
  return map;
});

const equipmentCount = computed(() => equipment.value.length);
const activeRentalsCount = computed(
  () => visibleOrders.value.filter((order) => activeStatuses.has(order.status.status_name)).length
);
const activeRentalsByClientId = computed(() => {
  const map = new Map<number, number>();
  for (const order of visibleOrders.value) {
    if (!activeStatuses.has(order.status.status_name)) {
      continue;
    }
    map.set(order.client_id, (map.get(order.client_id) ?? 0) + 1);
  }
  return map;
});

function orderInteractionTime(order: RentalOrder) {
  const startTime = new Date(order.start_time).getTime();
  const expectedReturnTime = new Date(order.expected_return_time).getTime();
  const actualReturnTime = order.actual_return_time
    ? new Date(order.actual_return_time).getTime()
    : Number.NEGATIVE_INFINITY;
  return Math.max(startTime, expectedReturnTime, actualReturnTime);
}

const latestInteractionByClientId = computed(() => {
  const map = new Map<number, number>();
  for (const order of visibleOrders.value) {
    const current = map.get(order.client_id) ?? Number.NEGATIVE_INFINITY;
    const next = orderInteractionTime(order);
    if (next > current) {
      map.set(order.client_id, next);
    }
  }
  return map;
});

const recentClientsWithInteractions = computed(() =>
  visibleClients.value
    .filter((client) => latestInteractionByClientId.value.has(client.id))
    .slice()
    .sort((a, b) => {
      const interactionDiff =
        (latestInteractionByClientId.value.get(b.id) ?? 0) -
        (latestInteractionByClientId.value.get(a.id) ?? 0);
      if (interactionDiff !== 0) {
        return interactionDiff;
      }
      return b.id - a.id;
    })
);

const currentMonthIncome = computed(() => {
  const now = new Date();
  return visibleOrders.value
    .filter((order) => {
      const orderDate = new Date(order.start_time);
      return orderDate.getMonth() === now.getMonth() && orderDate.getFullYear() === now.getFullYear();
    })
    .reduce((sum, order) => sum + Number(order.total_amount), 0);
});

const returnedOrders = computed(() =>
  visibleOrders.value
    .filter((order) => order.status.status_name === "returned" && order.actual_return_time)
    .sort((a, b) => {
      const aTime = a.actual_return_time ? new Date(a.actual_return_time).getTime() : 0;
      const bTime = b.actual_return_time ? new Date(b.actual_return_time).getTime() : 0;
      return bTime - aTime;
    })
    .slice(0, 6)
);

const activeOrders = computed(() =>
  visibleOrders.value
    .filter((order) => activeStatuses.has(order.status.status_name))
    .slice(0, 7)
);

const categoryUsage = computed(() => {
  const counts = new Map<number, number>();
  for (const unit of equipment.value) {
    counts.set(unit.category_id, (counts.get(unit.category_id) ?? 0) + 1);
  }
  return categories.value.map((category) => ({
    id: category.id,
    name: normalizeCategoryName(category.name) ?? category.name,
    count: counts.get(category.id) ?? 0
  }));
});

const monthlyTrend = computed(() => {
  const now = new Date();
  const currentIncome = currentMonthIncome.value;
  const baselineIncome = currentIncome > 0 ? currentIncome : 350000;
  const result: Array<{ label: string; value: number; isCurrent: boolean }> = [];

  for (let offset = 5; offset >= 0; offset -= 1) {
    const d = new Date(now.getFullYear(), now.getMonth() - offset, 1);
    const isCurrent = offset === 0;
    const index = 5 - offset;
    const projected = Math.round(baselineIncome * (PREVIOUS_MONTH_VARIATION_FACTORS[index] ?? 1));
    const adjustedProjected = projected + (PREVIOUS_MONTH_ADJUSTMENTS[index] ?? 0);
    const monthIncome = isCurrent
      ? currentIncome
      : Math.min(500000, Math.max(150000 + index * 6000, adjustedProjected));

    result.push({
      label: MONTH_LABELS_UA_SHORT[d.getMonth()],
      value: monthIncome,
      isCurrent
    });
  }

  const usedValues = new Set<number>();
  for (const point of result) {
    let nextValue = Math.max(1, Math.round(point.value));
    while (usedValues.has(nextValue)) {
      nextValue += 1000;
    }
    point.value = nextValue;
    usedValues.add(nextValue);
  }

  return result;
});

const maxTrendValue = computed(() => Math.max(...monthlyTrend.value.map((item) => item.value), 1));

function formatIncomeCompact(value: number) {
  return `${Math.round(value / 1000)}к`;
}

function clientName(clientId: number) {
  const client = visibleClients.value.find((item) => item.id === clientId);
  if (!client) {
    return `Клієнт #${clientId}`;
  }
  return `${client.first_name} ${client.last_name}`;
}

function orderPrimaryEquipment(order: RentalOrder) {
  const equipmentId = order.items[0]?.equipment_id;
  if (!equipmentId) {
    return null;
  }
  return equipmentById.value.get(equipmentId) ?? null;
}

function orderItemName(order: RentalOrder) {
  const mockName = order.items[0]?.mock_item_name?.trim();
  if (mockName) {
    return mockName;
  }
  const found = orderPrimaryEquipment(order);
  if (!found) {
    const itemId = order.items[0]?.equipment_id;
    return `Спорядження #${itemId ?? "?"}`;
  }
  return found.name;
}

function categoryNameByEquipmentId(equipmentId: number) {
  const unit = equipmentById.value.get(equipmentId);
  if (!unit) {
    return "Невідома категорія";
  }
  return categoryById.value.get(unit.category_id) ?? "Невідома категорія";
}

function isPastExpected(order: RentalOrder) {
  return new Date(order.expected_return_time).getTime() < Date.now();
}

function effectiveOrderStatus(order: RentalOrder) {
  if (order.status.status_name === "issued" && isPastExpected(order)) {
    return "overdue";
  }
  return order.status.status_name;
}

function overdueDays(order: RentalOrder) {
  if (effectiveOrderStatus(order) !== "overdue") {
    return 0;
  }
  const expected = new Date(order.expected_return_time).getTime();
  const diff = Date.now() - expected;
  if (diff <= 0) {
    return 0;
  }
  return Math.ceil(diff / msInDay);
}

function overdueFee(order: RentalOrder) {
  const days = overdueDays(order);
  if (!days) {
    return 0;
  }
  return Number(order.total_amount) * overdueRate * days;
}

function orderTotalWithFee(order: RentalOrder) {
  return Number(order.total_amount) + overdueFee(order);
}

function equipmentStatusClass(status: string) {
  if (status === "available" || status === "issued") {
    return "ok";
  }
  if (status === "maintenance" || status === "overdue") {
    return "danger";
  }
  return "warn";
}

function equipmentStatusLabel(status: string) {
  if (status === "available") {
    return "Доступно";
  }
  if (status === "issued") {
    return "В оренді";
  }
  if (status === "reserved") {
    return "Резерв";
  }
  return "В ремонті";
}

function orderStatusLabel(status: string) {
  switch (status) {
    case "created":
      return "Створено";
    case "confirmed":
      return "Підтверджено";
    case "issued":
      return "Активно";
    case "returned":
      return "Завершено";
    case "overdue":
      return "Прострочено";
    case "canceled":
      return "Скасовано";
    default:
      return status;
  }
}

function depositTypeLabel(type: RentalOrder["deposit_type"]) {
  if (type === "passport") {
    return "Паспорт";
  }
  if (type === "driver_license") {
    return "Водійське";
  }
  if (type === "cash") {
    return "Гроші";
  }
  return "Не вказано";
}

function depositTypeClass(type: RentalOrder["deposit_type"]) {
  if (type === "cash") {
    return "deposit-cash";
  }
  if (type === "passport" || type === "driver_license") {
    return "deposit-document";
  }
  return "deposit-unknown";
}

function readNumericIdSet(storageKey: string) {
  try {
    const rawValue = localStorage.getItem(storageKey);
    if (!rawValue) {
      return new Set<number>();
    }
    const parsed = JSON.parse(rawValue);
    if (!Array.isArray(parsed)) {
      return new Set<number>();
    }
    const ids = parsed
      .map((value) => Number(value))
      .filter((value) => Number.isInteger(value) && value > 0);
    return new Set<number>(ids);
  } catch {
    return new Set<number>();
  }
}

function saveNumericIdSet(storageKey: string, ids: Set<number>) {
  localStorage.setItem(storageKey, JSON.stringify(Array.from(ids).sort((a, b) => a - b)));
}

function syncScenarioStateForVisibleClients() {
  demoProfileInitialized.value = localStorage.getItem(DEMO_PROFILE_INIT_KEY) === "1";
  const existingClientIds = new Set(visibleClients.value.map((client) => client.id));

  const cleanIds = new Set(
    Array.from(readNumericIdSet(DEMO_PROFILE_CLEAN_KEY)).filter((clientId) => existingClientIds.has(clientId))
  );
  demoProfileCleanClientIds.value = cleanIds;
  saveNumericIdSet(DEMO_PROFILE_CLEAN_KEY, cleanIds);

  if (!demoProfileInitialized.value) {
    const initialBaselineIds = new Set(
      Array.from(existingClientIds).filter((clientId) => !cleanIds.has(clientId))
    );
    demoProfileBaselineClientIds.value = initialBaselineIds;
    saveNumericIdSet(DEMO_PROFILE_BASELINE_KEY, initialBaselineIds);
    localStorage.setItem(DEMO_PROFILE_INIT_KEY, "1");
    demoProfileInitialized.value = true;
    return;
  }

  let baselineIds = new Set(
    Array.from(readNumericIdSet(DEMO_PROFILE_BASELINE_KEY)).filter(
      (clientId) => existingClientIds.has(clientId) && !cleanIds.has(clientId)
    )
  );

  if (baselineIds.size === 0 && existingClientIds.size > 0) {
    baselineIds = new Set(
      Array.from(existingClientIds).filter((clientId) => !cleanIds.has(clientId))
    );
  }

  demoProfileBaselineClientIds.value = baselineIds;
  saveNumericIdSet(DEMO_PROFILE_BASELINE_KEY, baselineIds);
}

function buildScenarioOrders(clientId: number): RentalOrder[] {
  const pattern = DEMO_STATUS_PATTERNS[clientId % DEMO_STATUS_PATTERNS.length] ?? DEMO_STATUS_PATTERNS[0];
  const depositPattern: Array<RentalOrder["deposit_type"]> = ["cash", "passport", "driver_license"];

  return pattern
    .map((statusName, index) => {
      const seed = clientId * 97 + index * 31;
      const startedDaysAgo = 6 + (seed % 80);
      const rentalDurationDays = 1 + (seed % 4);
      const totalAmount = 1200 + (seed % 7200);
      const itemName = DEMO_ITEM_NAMES[(seed + index) % DEMO_ITEM_NAMES.length];

      const startDate = new Date();
      startDate.setHours(10, 0, 0, 0);
      startDate.setDate(startDate.getDate() - startedDaysAgo);

      const expectedReturnDate = new Date(startDate);
      expectedReturnDate.setDate(expectedReturnDate.getDate() + rentalDurationDays);

      return {
        id: -(clientId * 100 + index + 1),
        client_id: clientId,
        deposit_type: depositPattern[(clientId + index) % depositPattern.length],
        start_time: startDate.toISOString(),
        expected_return_time: expectedReturnDate.toISOString(),
        actual_return_time: null,
        total_amount: String(totalAmount),
        status: { status_name: statusName },
        items: [
          {
            equipment_id: 0,
            mock_item_name: itemName
          }
        ]
      };
    })
    .sort((a, b) => new Date(a.expected_return_time).getTime() - new Date(b.expected_return_time).getTime());
}

async function syncOverdueOrders(currentOrders: RentalOrder[]) {
  const shouldTransition = currentOrders.filter(
    (order) => order.status.status_name === "issued" && isPastExpected(order)
  );
  if (!shouldTransition.length) {
    return false;
  }

  let hasUpdates = false;
  await Promise.all(
    shouldTransition.map(async (order) => {
      try {
        await http.post(`/orders/${order.id}/transition`, { new_status: "overdue" });
        hasUpdates = true;
      } catch {
        error.value = "Частину прострочених замовлень не вдалося оновити автоматично.";
      }
    })
  );
  return hasUpdates;
}

async function loadDashboard() {
  loading.value = true;
  error.value = "";
  try {
    const [equipmentRes, clientsRes, categoriesRes, ordersRes] = await Promise.all([
      http.get<Equipment[]>("/equipment/"),
      http.get<Client[]>("/clients/"),
      http.get<Category[]>("/equipment/categories"),
      http.get<RentalOrder[]>("/orders/")
    ]);
    equipment.value = equipmentRes.data;
    clients.value = clientsRes.data;
    syncScenarioStateForVisibleClients();
    categories.value = categoriesRes.data;
    orders.value = ordersRes.data;

    const hasOverdueUpdates = await syncOverdueOrders(orders.value);
    if (hasOverdueUpdates) {
      const refreshedOrders = await http.get<RentalOrder[]>("/orders/");
      orders.value = refreshedOrders.data;
    }
  } catch {
    error.value = "Не вдалося завантажити дашборд. Перевірте підключення до API.";
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void loadDashboard();
});
</script>

<template>
  <section class="dashboard-grid">
    <p v-if="error" class="error">{{ error }}</p>
    <div v-if="loading" class="loading panel">Завантаження дашборду...</div>

    <template v-else>
      <article class="panel block">
        <header class="block-head">
          <h2>Дашборд</h2>
          <p>Оперативні показники за поточний період</p>
        </header>

        <div class="metrics">
          <div class="metric">
            <span class="metric-icon"><i class="pi pi-box"></i></span>
            <p>Всього спорядження</p>
            <strong>{{ equipmentCount }}</strong>
          </div>
          <div class="metric">
            <span class="metric-icon"><i class="pi pi-send"></i></span>
            <p>В прокаті (активно)</p>
            <strong>{{ activeRentalsCount }}</strong>
          </div>
          <div class="metric">
            <span class="metric-icon"><i class="pi pi-wallet"></i></span>
            <p>Дохід (місяць)</p>
            <strong>{{ Math.round(currentMonthIncome) }} грн</strong>
          </div>
          <div class="metric chart">
            <p>Прокат за місяць</p>
            <div class="line-chart">
              <div
                v-for="point in monthlyTrend"
                :key="point.label"
                :class="['bar-slot', { current: point.isCurrent }]"
              >
                <span class="bar-value">{{ formatIncomeCompact(point.value) }}</span>
                <div
                  :class="['bar', { current: point.isCurrent }]"
                  :style="{ height: `${Math.max((point.value / maxTrendValue) * 100, 12)}%` }"
                  :title="`${point.label}: ${Math.round(point.value).toLocaleString('uk-UA')} грн`"
                ></div>
              </div>
            </div>
            <div class="chart-labels">
              <span
                v-for="point in monthlyTrend"
                :key="`label-${point.label}`"
                :class="{ current: point.isCurrent }"
              >
                {{ point.label }}
              </span>
            </div>
          </div>
        </div>

        <div class="subtable">
          <h3>Останні повернення</h3>
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Клієнт</th>
                <th>Дата</th>
                <th>Спорядження</th>
                <th>Статус</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="order in returnedOrders" :key="order.id">
                <td>#{{ String(order.id).padStart(3, "0") }}</td>
                <td>{{ clientName(order.client_id) }}</td>
                <td>{{ new Date(order.actual_return_time ?? order.expected_return_time).toLocaleDateString("uk-UA") }}</td>
                <td>{{ orderItemName(order) }}</td>
                <td><span class="pill ok">Повернено</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>

      <article class="panel block block-stock">
        <header class="block-head">
          <h2>Склад</h2>
          <p>Категорії та поточний стан інвентарю</p>
        </header>
        <div class="inventory-layout">
          <aside class="category-list">
            <h3>Категорія</h3>
            <ul>
              <li v-for="category in categoryUsage" :key="category.id">
                <span>{{ category.name }}</span>
                <strong>{{ category.count }}</strong>
              </li>
            </ul>
          </aside>

          <div class="inventory-table">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Товар</th>
                  <th>Бренд</th>
                  <th>Розмір</th>
                  <th>Ціна</th>
                  <th>Статус</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in equipment" :key="item.id">
                  <td>{{ String(item.id).padStart(3, "0") }}</td>
                  <td>
                    <span class="item-cell">
                      <CategoryIcon :category="categoryById.get(item.category_id) ?? 'Невідома категорія'" :size="18" />
                      <span>{{ item.name }}</span>
                    </span>
                  </td>
                  <td>{{ item.brand_model }}</td>
                  <td>{{ item.size ?? "-" }}</td>
                  <td>{{ Number(item.rental_cost).toFixed(0) }}</td>
                  <td>
                    <span :class="['pill', equipmentStatusClass(item.current_status)]">
                      {{ equipmentStatusLabel(item.current_status) }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </article>

      <article class="panel block">
        <header class="block-head">
          <h2>Клієнти</h2>
          <p>Останні клієнти та активні прокати</p>
        </header>
        <table>
          <thead>
            <tr>
              <th>Клієнт ID</th>
              <th>Ім'я</th>
              <th>Активні прокати</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!recentClientsWithInteractions.length">
              <td colspan="3" class="empty">Клієнтів поки немає.</td>
            </tr>
            <tr v-for="client in recentClientsWithInteractions.slice(0, 8)" :key="client.id">
              <td>#{{ String(client.id).padStart(3, "0") }}</td>
              <td>{{ client.first_name }} {{ client.last_name }}</td>
              <td>{{ activeRentalsByClientId.get(client.id) ?? 0 }}</td>
            </tr>
          </tbody>
        </table>
      </article>

      <article class="panel block">
        <header class="block-head">
          <h2>Активний прокат</h2>
          <p>Поточні замовлення та їхній стан</p>
        </header>
        <table>
          <thead>
            <tr>
              <th>Клієнт</th>
              <th>Товар</th>
              <th>Дата</th>
              <th>Сума</th>
              <th>Застава</th>
              <th>Статус</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!activeOrders.length">
              <td colspan="6" class="empty">Активних прокатів наразі немає.</td>
            </tr>
            <tr v-for="order in activeOrders" :key="order.id">
              <td>{{ clientName(order.client_id) }}</td>
              <td>
                <span class="item-cell">
                  <CategoryIcon :category="categoryNameByEquipmentId(order.items[0]?.equipment_id ?? 0)" :size="18" />
                  <span>{{ orderItemName(order) }}</span>
                </span>
              </td>
              <td>{{ new Date(order.start_time).toLocaleDateString("uk-UA") }}</td>
              <td>
                <div class="sum-main">{{ Math.round(orderTotalWithFee(order)) }} грн</div>
                <small v-if="overdueFee(order) > 0" class="sum-overdue">
                  +{{ Math.round(overdueFee(order)) }} грн ({{ overdueDays(order) }} дн.)
                </small>
              </td>
              <td>
                <span :class="['pill', depositTypeClass(order.deposit_type)]">
                  {{ depositTypeLabel(order.deposit_type) }}
                </span>
              </td>
              <td>
                <span :class="['pill', equipmentStatusClass(effectiveOrderStatus(order))]">
                  {{ orderStatusLabel(effectiveOrderStatus(order)) }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </article>
    </template>
  </section>
</template>

<style scoped>
.dashboard-grid {
  display: grid;
  grid-template-columns: minmax(420px, 0.88fr) minmax(520px, 1.12fr);
  gap: 0.9rem;
}

.block {
  padding: 1.06rem;
  overflow: hidden;
}

.block-stock {
  display: flex;
  flex-direction: column;
}

.block-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 0.8rem;
  margin-bottom: 0.7rem;
}

.block-head p {
  color: var(--text-muted);
  font-size: 0.82rem;
}

.metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.55rem;
}

.metric {
  border-radius: 12px;
  border: 1px solid #c4dce6;
  background: linear-gradient(180deg, #ffffff 0%, #f2fbff 100%);
  padding: 0.82rem;
}

.metric p {
  color: #4d7384;
  font-size: 0.82rem;
}

.metric strong {
  display: block;
  margin-top: 0.42rem;
  font-size: 1.45rem;
  font-family: "Exo 2", sans-serif;
}

.metric-icon {
  width: 32px;
  height: 32px;
  border-radius: 999px;
  display: inline-grid;
  place-items: center;
  background: #d5f0f7;
  margin-bottom: 0.4rem;
  color: #2d6078;
}

.metric.chart {
  grid-column: 1 / -1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-width: 0;
  margin-top: 0.12rem;
}

.line-chart {
  height: 132px;
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  align-items: stretch;
  gap: 0.3rem;
  padding: 0.42rem 0.35rem 0.3rem;
  border: 1px solid #d5e6ee;
  border-radius: 10px;
  background:
    linear-gradient(180deg, #f9fdff 0%, #eef8fc 100%),
    repeating-linear-gradient(
      to top,
      rgba(67, 132, 165, 0.08) 0px,
      rgba(67, 132, 165, 0.08) 1px,
      transparent 1px,
      transparent 21px
    );
}

.bar-slot {
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  align-items: stretch;
  gap: 0.2rem;
}

.bar-value {
  text-align: center;
  font-size: 0.56rem;
  font-weight: 700;
  color: #678798;
  white-space: nowrap;
}

.bar-slot.current .bar-value {
  color: #1f5f7c;
}

.bar {
  width: 100%;
  border-radius: 6px 6px 3px 3px;
  background: linear-gradient(180deg, #78c2e2 0%, #6bd5bc 100%);
  min-height: 6px;
}

.bar.current {
  background: linear-gradient(180deg, #67b5df 0%, #45b99a 100%);
  box-shadow: 0 0 0 1px rgba(57, 131, 171, 0.25);
}

.chart-labels {
  margin-top: 0.35rem;
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  justify-items: center;
  gap: 0.3rem;
  color: #5a7f90;
  font-size: 0.62rem;
  font-weight: 700;
}

.chart-labels span {
  white-space: nowrap;
}

.chart-labels span.current {
  color: #1f5f7c;
}

.subtable {
  margin-top: 0.8rem;
}

.subtable h3 {
  margin-bottom: 0.45rem;
}

table {
  width: 100%;
  border-collapse: collapse;
  background: #fff;
  border: 1px solid #cce0e8;
  border-radius: 10px;
  overflow: hidden;
}

thead {
  background: linear-gradient(100deg, #9fd3ea 0%, #b8e2ef 100%);
}

th,
td {
  border-bottom: 1px solid #e2edf2;
  text-align: left;
  padding: 0.6rem;
}

th {
  color: #1e4d63;
  font-size: 0.83rem;
}

tbody tr:hover {
  background: #f0f9fd;
}

.inventory-layout {
  display: grid;
  grid-template-columns: 118px minmax(0, 1fr);
  gap: 0.45rem;
  flex: 1;
  min-height: clamp(360px, 54vh, 680px);
}

.inventory-table {
  min-width: 0;
  width: 100%;
  overflow: auto;
  height: 100%;
  max-height: none;
  scrollbar-gutter: stable;
  border: 1px solid #cce0e8;
  border-radius: 10px;
  background: #fff;
}

.category-list {
  height: 100%;
}

.inventory-table table {
  border: none;
  border-radius: 0;
  min-width: 0;
  width: 100%;
  table-layout: fixed;
}

.inventory-table th,
.inventory-table td {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  overflow-wrap: normal;
  word-break: normal;
}

.inventory-table th:nth-child(1),
.inventory-table td:nth-child(1) {
  width: 10%;
}

.inventory-table th:nth-child(2),
.inventory-table td:nth-child(2) {
  width: 34%;
}

.inventory-table th:nth-child(3),
.inventory-table td:nth-child(3) {
  width: 18%;
}

.inventory-table th:nth-child(4),
.inventory-table td:nth-child(4) {
  width: 11%;
  text-align: center;
}

.inventory-table th:nth-child(5),
.inventory-table td:nth-child(5) {
  width: 11%;
  text-align: center;
}

.inventory-table th:nth-child(6),
.inventory-table td:nth-child(6) {
  width: 16%;
}

.inventory-table thead th {
  position: sticky;
  top: 0;
  z-index: 1;
}

.category-list {
  border: 1px solid #cae0e9;
  border-radius: 10px;
  padding: 0.38rem;
  background: #fcffff;
}

.category-list h3 {
  margin-bottom: 0.35rem;
  font-size: 0.92rem;
}

.category-list ul {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 0.35rem;
}

.category-list li {
  border: 1px solid #d3e7ef;
  border-radius: 10px;
  padding: 0.33rem 0.4rem;
  background: linear-gradient(120deg, #e5f4fb 0%, #e9faf5 100%);
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 700;
  color: #235369;
  font-size: 0.82rem;
}

.item-cell {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  min-width: 0;
  max-width: 100%;
}

.item-cell > span:last-child {
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.inventory-table .pill {
  white-space: nowrap;
}

.sum-main {
  font-weight: 700;
}

.sum-overdue {
  color: var(--danger);
  font-weight: 700;
}

.pill.deposit-cash {
  background: linear-gradient(120deg, #7ca8d8 0%, #6b8fc6 100%);
  color: #fff;
}

.pill.deposit-document {
  background: linear-gradient(120deg, #8bb8ac 0%, #6ba397 100%);
  color: #fff;
}

.pill.deposit-unknown {
  background: #d6e5ec;
  color: #3e6271;
}

.empty {
  text-align: center;
  color: var(--text-muted);
  font-weight: 700;
}

.loading {
  padding: 0.85rem;
  grid-column: 1 / -1;
}

.error {
  grid-column: 1 / -1;
  color: var(--danger);
  font-weight: 700;
}

@media (max-width: 1400px) {
  .metrics {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .metric.chart {
    grid-column: 1 / -1;
  }
}

@media (max-width: 1200px) {
  .metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .metric.chart {
    grid-column: 1 / -1;
  }
}

@media (max-width: 990px) {
  .dashboard-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 700px) {
  .metrics {
    grid-template-columns: 1fr;
  }

  .inventory-layout {
    grid-template-columns: 1fr;
  }

  .block-head {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
