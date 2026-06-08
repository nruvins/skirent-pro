<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import type { AxiosError } from "axios";

import { http } from "../api/http";
import CategoryIcon from "../components/CategoryIcon.vue";
import { isDemoClient, nonDemoClientIds } from "../utils/clientFilters";

interface Client {
  id: number;
  first_name: string;
  last_name: string;
  phone_number: string;
}

interface Category {
  id: number;
  name: string;
}

type EquipmentStatus = "available" | "reserved" | "issued" | "maintenance";
type DepositType = "cash" | "passport" | "driver_license";

interface Equipment {
  id: number;
  category_id: number;
  name: string;
  brand_model: string;
  size: string | null;
  rental_cost: string;
  current_status: EquipmentStatus;
}

interface OrderStatus {
  id: number;
  status_name: string;
}

interface OrderItem {
  id: number;
  equipment_id: number;
  locked_price: string;
  discount_applied: string;
  mock_item_name?: string;
}

interface RentalOrder {
  id: number;
  client_id: number;
  employee_id: number;
  deposit_type?: DepositType;
  status: OrderStatus;
  start_time: string;
  expected_return_time: string;
  actual_return_time: string | null;
  total_amount: string;
  items: OrderItem[];
}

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

const steps = ["Клієнт", "Спорядження", "Період", "Розрахунок"];
const step = ref(1);
const clients = ref<Client[]>([]);
const categories = ref<Category[]>([]);
const equipment = ref<Equipment[]>([]);
const orders = ref<RentalOrder[]>([]);
const selectedClientId = ref<number | null>(null);
const expectedReturnTime = ref("");
const selectedEquipmentIds = ref<number[]>([]);
const depositType = ref<DepositType>("cash");
const createdOrderId = ref<number | null>(null);
const receiptHint = ref("");
const printingReceipt = ref(false);
let successTimeoutId: number | null = null;
let receiptTimeoutId: number | null = null;

const error = ref("");
const success = ref("");
const loading = ref(false);
const submitting = ref(false);
const transitioningOrderId = ref<number | null>(null);
const demoProfileBaselineClientIds = ref<Set<number>>(new Set());
const demoProfileCleanClientIds = ref<Set<number>>(new Set());
const demoProfileInitialized = ref(localStorage.getItem(DEMO_PROFILE_INIT_KEY) === "1");

const activeStatuses = new Set(["created", "confirmed", "issued", "overdue"]);
const orderTransitions: Record<string, string[]> = {
  created: ["confirmed", "canceled"],
  confirmed: ["issued", "canceled"],
  issued: ["returned", "overdue"],
  overdue: ["returned"],
  returned: [],
  canceled: []
};
const msInDay = 1000 * 60 * 60 * 24;
const overdueRate = 0.1;
const CASH_DEPOSIT_AMOUNT = 2500;

const DEPOSIT_OPTIONS: Array<{
  value: DepositType;
  label: string;
  summaryLabel: string;
  amount: number;
}> = [
  { value: "passport", label: "Паспорт", summaryLabel: "Паспорт", amount: 0 },
  { value: "driver_license", label: "Водійське", summaryLabel: "Водійське", amount: 0 },
  { value: "cash", label: "Гроші (2500 грн)", summaryLabel: "2500 грн", amount: CASH_DEPOSIT_AMOUNT }
];

const visibleClients = computed(() =>
  clients.value
    .filter((client) => !isDemoClient(client))
    .slice()
    .sort((a, b) => {
      const lastNameCompare = a.last_name.localeCompare(b.last_name, "uk-UA", {
        sensitivity: "base"
      });
      if (lastNameCompare !== 0) {
        return lastNameCompare;
      }

      const firstNameCompare = a.first_name.localeCompare(b.first_name, "uk-UA", {
        sensitivity: "base"
      });
      if (firstNameCompare !== 0) {
        return firstNameCompare;
      }

      return a.id - b.id;
    })
);

const visibleClientIds = computed(() => nonDemoClientIds(clients.value));

const selectedClient = computed(() =>
  visibleClients.value.find((client) => client.id === selectedClientId.value) ?? null
);

const categoryById = computed(() => {
  const map = new Map<number, string>();
  for (const category of categories.value) {
    map.set(category.id, category.name);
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

const rentableEquipment = computed(() =>
  equipment.value.filter((item) => item.current_status !== "maintenance")
);

const selectedItems = computed(() =>
  equipment.value.filter((item) => selectedEquipmentIds.value.includes(item.id))
);

const durationDays = computed(() => {
  if (!expectedReturnTime.value) {
    return 1;
  }
  const now = new Date();
  const expected = new Date(expectedReturnTime.value);
  const diff = Math.ceil((expected.getTime() - now.getTime()) / msInDay);
  return diff > 0 ? diff : 1;
});

const subtotal = computed(() =>
  selectedItems.value.reduce((sum, item) => sum + Number(item.rental_cost) * durationDays.value, 0)
);

const depositAmount = computed(() => {
  const selectedOption = DEPOSIT_OPTIONS.find((option) => option.value === depositType.value);
  return selectedOption?.amount ?? 0;
});

const selectedDepositLabel = computed(() => {
  const selectedOption = DEPOSIT_OPTIONS.find((option) => option.value === depositType.value);
  return selectedOption?.summaryLabel ?? "Не вказано";
});

const amountToPayNow = computed(() => subtotal.value + depositAmount.value);

const realOrdersByClient = computed(() => {
  const map = new Map<number, RentalOrder[]>();
  for (const order of orders.value) {
    const current = map.get(order.client_id) ?? [];
    current.push(order);
    map.set(order.client_id, current);
  }
  return map;
});

const scenarioActiveOrders = computed(() => {
  const list: RentalOrder[] = [];
  for (const client of visibleClients.value) {
    if (!demoProfileBaselineClientIds.value.has(client.id) || demoProfileCleanClientIds.value.has(client.id)) {
      continue;
    }
    const realClientOrders = realOrdersByClient.value.get(client.id) ?? [];
    if (realClientOrders.length > 0) {
      continue;
    }
    const scenarioOrders = buildScenarioOrders(client.id).filter((order) =>
      activeStatuses.has(order.status.status_name)
    );
    list.push(...scenarioOrders);
  }
  return list;
});

const activeOrders = computed(() =>
  [...orders.value, ...scenarioActiveOrders.value]
    .filter(
      (order) =>
        activeStatuses.has(order.status.status_name) && visibleClientIds.value.has(order.client_id)
    )
    .slice()
    .sort(
      (a, b) =>
        new Date(a.expected_return_time).getTime() - new Date(b.expected_return_time).getTime()
    )
);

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

  // Self-heal broken local state: if baseline disappeared, restore for current clients.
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
  const depositPattern: DepositType[] = ["cash", "passport", "driver_license"];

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
        employee_id: 0,
        deposit_type: depositPattern[(clientId + index) % depositPattern.length],
        status: { id: 0, status_name: statusName },
        start_time: startDate.toISOString(),
        expected_return_time: expectedReturnDate.toISOString(),
        actual_return_time: null,
        total_amount: String(totalAmount),
        items: [
          {
            id: -(clientId * 1000 + index + 1),
            equipment_id: 0,
            locked_price: String(totalAmount),
            discount_applied: "0",
            mock_item_name: itemName
          }
        ]
      };
    })
    .sort((a, b) => new Date(b.start_time).getTime() - new Date(a.start_time).getTime());
}

function isScenarioOrder(order: RentalOrder) {
  return order.id < 0;
}

function categoryNameByEquipmentId(equipmentId: number) {
  const unit = equipmentById.value.get(equipmentId);
  if (!unit) {
    return "Невідома категорія";
  }
  return categoryById.value.get(unit.category_id) ?? "Невідома категорія";
}

function orderPrimaryEquipment(order: RentalOrder) {
  const equipmentId = order.items[0]?.equipment_id;
  if (!equipmentId) {
    return null;
  }
  return equipmentById.value.get(equipmentId) ?? null;
}

function isEquipmentSelectable(item: Equipment) {
  return item.current_status === "available";
}

function equipmentStatusLabel(status: EquipmentStatus) {
  if (status === "available") {
    return "Вільно";
  }
  if (status === "reserved") {
    return "Резерв";
  }
  if (status === "issued") {
    return "В оренді";
  }
  return "В ремонті";
}

function statusClass(status: string) {
  if (status === "available" || status === "issued") {
    return "ok";
  }
  if (status === "overdue" || status === "maintenance") {
    return "danger";
  }
  return "warn";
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
      return "Повернено";
    case "overdue":
      return "Прострочено";
    case "canceled":
      return "Скасовано";
    default:
      return status;
  }
}

function clientName(clientId: number) {
  const found = visibleClients.value.find((client) => client.id === clientId);
  return found ? `${found.first_name} ${found.last_name}` : `Клієнт #${clientId}`;
}

function orderItemLabel(order: RentalOrder) {
  const mockName = order.items[0]?.mock_item_name?.trim();
  if (mockName) {
    return mockName;
  }
  const primary = orderPrimaryEquipment(order);
  if (!primary) {
    const equipmentId = order.items[0]?.equipment_id;
    return `Спорядження #${equipmentId ?? "?"}`;
  }
  return primary.name;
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

function depositTypeLabel(type: DepositType | undefined) {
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

function depositTypeClass(type: DepositType | undefined) {
  if (type === "cash") {
    return "deposit-cash";
  }
  if (type === "passport" || type === "driver_license") {
    return "deposit-document";
  }
  return "deposit-unknown";
}

function canTransition(order: RentalOrder, targetStatus: string) {
  if (isScenarioOrder(order)) {
    return false;
  }
  const allowed = orderTransitions[order.status.status_name] ?? [];
  return allowed.includes(targetStatus);
}

function availableTransitions(order: RentalOrder) {
  return orderTransitions[order.status.status_name] ?? [];
}

function humanizeTransitionError(detail: string, orderId: number) {
  if (detail === "Order not found") {
    return `Замовлення #${orderId} не знайдено.`;
  }
  if (detail.startsWith("Equipment #") && detail.endsWith("not found")) {
    return "Пов'язане спорядження не знайдено. Оновіть сторінку.";
  }
  const transitionMatch = detail.match(/^Transition ([a-z_]+) -> ([a-z_]+) is not allowed$/);
  if (transitionMatch) {
    const fromStatus = transitionMatch[1] ?? "";
    const toStatus = transitionMatch[2] ?? "";
    return `Перехід ${orderStatusLabel(fromStatus)} -> ${orderStatusLabel(toStatus)} недоступний для замовлення #${orderId}.`;
  }
  return detail;
}

function scheduleSuccessHide() {
  if (successTimeoutId !== null) {
    window.clearTimeout(successTimeoutId);
  }
  successTimeoutId = window.setTimeout(() => {
    success.value = "";
    successTimeoutId = null;
  }, 4500);
}

function scheduleReceiptHintHide() {
  if (receiptTimeoutId !== null) {
    window.clearTimeout(receiptTimeoutId);
  }
  receiptTimeoutId = window.setTimeout(() => {
    receiptHint.value = "";
    receiptTimeoutId = null;
  }, 4500);
}

function escapeHtml(value: string) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function getOrderForReceipt(orderId: number) {
  const fromList = orders.value.find((order) => order.id === orderId);
  if (fromList) {
    return fromList;
  }
  const response = await http.get<RentalOrder>(`/orders/${orderId}`);
  return response.data;
}

function buildReceiptMarkup(order: RentalOrder) {
  const orderNumber = String(order.id).padStart(3, "0");
  const client = clients.value.find((item) => item.id === order.client_id);
  const clientFullName = client ? `${client.first_name} ${client.last_name}` : `Клієнт #${order.client_id}`;
  const clientPhone = client?.phone_number ?? "-";
  const startDate = new Date(order.start_time);
  const expectedDate = new Date(order.expected_return_time);
  const rentalDays = Math.max(
    1,
    Math.ceil((expectedDate.getTime() - startDate.getTime()) / (1000 * 60 * 60 * 24))
  );
  const subtotalAmount = Math.round(Number(order.total_amount));
  const depositCashAmount = order.deposit_type === "cash" ? CASH_DEPOSIT_AMOUNT : 0;
  const payNowAmount = subtotalAmount + depositCashAmount;
  const barcodeValue = `PRF-${orderNumber}-${startDate.getFullYear()}${String(startDate.getMonth() + 1).padStart(2, "0")}${String(startDate.getDate()).padStart(2, "0")}`;
  const itemRows = order.items
    .map((item, index) => {
      const equipmentItem = equipmentById.value.get(item.equipment_id);
      const itemName = equipmentItem?.name ?? `Спорядження #${item.equipment_id}`;
      const unitPrice = Math.round(Number(item.locked_price) - Number(item.discount_applied));
      const rowTotal = unitPrice * rentalDays;
      return `
        <tr>
          <td>${index + 1}</td>
          <td>${escapeHtml(itemName)}</td>
          <td class="align-right">${unitPrice} грн/день</td>
          <td class="align-center">${rentalDays}</td>
          <td class="align-right"><strong>${rowTotal} грн</strong></td>
        </tr>
      `;
    })
    .join("");

  return `<!doctype html>
<html lang="uk">
  <head>
    <meta charset="UTF-8" />
    <title>Квитанція #${orderNumber}</title>
    <style>
      @page {
        size: A4;
        margin: 12mm;
      }
      * {
        box-sizing: border-box;
      }
      body {
        margin: 0;
        font-family: "Segoe UI", Arial, sans-serif;
        color: #1c3342;
      }
      .receipt {
        border: 1px solid #cfd8df;
        border-radius: 10px;
        padding: 18px;
      }
      .header {
        text-align: center;
        border-bottom: 1px solid #d7e1e8;
        padding-bottom: 10px;
        margin-bottom: 12px;
      }
      .brand {
        margin: 0;
        font-size: 24px;
        letter-spacing: 0.7px;
        font-weight: 800;
      }
      .subline {
        margin-top: 4px;
        font-size: 13px;
        color: #4e6675;
      }
      .order-row {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 16px;
        margin-bottom: 10px;
      }
      .order-meta {
        font-size: 13px;
        line-height: 1.55;
      }
      .barcode-wrap {
        text-align: right;
        min-width: 220px;
      }
      .barcode {
        height: 56px;
        border: 1px solid #cad6de;
        border-radius: 6px;
        background:
          repeating-linear-gradient(
            90deg,
            #141414 0px,
            #141414 1px,
            transparent 1px,
            transparent 3px,
            #141414 3px,
            #141414 5px,
            transparent 5px,
            transparent 7px
          );
      }
      .barcode-code {
        margin-top: 4px;
        font-size: 11px;
        letter-spacing: 1.2px;
        color: #566e7d;
      }
      .card {
        border: 1px solid #d9e2e9;
        border-radius: 8px;
        padding: 10px 12px;
        margin-bottom: 10px;
      }
      .grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px 16px;
      }
      .label {
        color: #5c7483;
        font-size: 12px;
        margin-bottom: 2px;
      }
      .value {
        font-size: 14px;
        font-weight: 700;
      }
      table {
        width: 100%;
        border-collapse: collapse;
        margin-top: 2px;
      }
      thead th {
        background: #f5f8fa;
        color: #2c4b5d;
        font-size: 12px;
        font-weight: 700;
        border-bottom: 1px solid #ced9e0;
        border-top: 1px solid #ced9e0;
        padding: 8px 7px;
        text-align: left;
      }
      tbody td {
        font-size: 13px;
        border-bottom: 1px solid #e3eaef;
        padding: 8px 7px;
      }
      .align-center {
        text-align: center;
      }
      .align-right {
        text-align: right;
      }
      .summary {
        margin-top: 12px;
        margin-left: auto;
        width: min(100%, 360px);
        display: grid;
        gap: 6px;
      }
      .summary .line {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        font-size: 14px;
      }
      .summary .total {
        font-size: 19px;
        font-weight: 800;
        border-top: 1px solid #bfcdd6;
        padding-top: 8px;
      }
      .signatures {
        margin-top: 24px;
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 30px;
      }
      .sign-block {
        padding-top: 30px;
        border-top: 1px solid #99acb8;
        text-align: center;
        color: #4d6574;
        font-size: 12px;
      }
      .foot {
        margin-top: 10px;
        text-align: center;
        color: #708795;
        font-size: 11px;
      }
    </style>
  </head>
  <body>
    <main class="receipt">
      <header class="header">
        <h1 class="brand">ПРОКАТ СПОРЯДЖЕННЯ ПРОФІ</h1>
        <div class="subline">м. Івано-Франківськ, вул. Буковельська, 12</div>
        <div class="subline">+380 (67) 000-00-77 | pro-rent@rental.ua</div>
      </header>

      <section class="order-row">
        <div class="order-meta">
          <div><strong>Квитанція № ${orderNumber}</strong></div>
          <div>Дата оформлення: ${startDate.toLocaleString("uk-UA")}</div>
          <div>Повернення до: ${expectedDate.toLocaleString("uk-UA")}</div>
        </div>
        <div class="barcode-wrap">
          <div class="barcode"></div>
          <div class="barcode-code">${barcodeValue}</div>
        </div>
      </section>

      <section class="card">
        <div class="grid">
          <div>
            <div class="label">Клієнт</div>
            <div class="value">${escapeHtml(clientFullName)}</div>
          </div>
          <div>
            <div class="label">Телефон</div>
            <div class="value">${escapeHtml(clientPhone)}</div>
          </div>
          <div>
            <div class="label">Тип застави</div>
            <div class="value">${escapeHtml(depositTypeLabel(order.deposit_type))}</div>
          </div>
          <div>
            <div class="label">Тривалість</div>
            <div class="value">${rentalDays} дн.</div>
          </div>
        </div>
      </section>

      <section class="card">
        <table>
          <thead>
            <tr>
              <th style="width: 48px;">№</th>
              <th>Товар</th>
              <th style="width: 120px;" class="align-right">Ціна/день</th>
              <th style="width: 75px;" class="align-center">Днів</th>
              <th style="width: 130px;" class="align-right">Сума</th>
            </tr>
          </thead>
          <tbody>${itemRows}</tbody>
        </table>

        <div class="summary">
          <div class="line"><span>Субтотал (вартість оренди):</span><strong>${subtotalAmount} грн</strong></div>
          <div class="line"><span>Застава грошима:</span><strong>${depositCashAmount} грн</strong></div>
          <div class="line total"><span>Загальна сума до сплати:</span><strong>${payNowAmount} грн</strong></div>
        </div>
      </section>

      <section class="signatures">
        <div class="sign-block">Клієнт (ПІБ, підпис)</div>
        <div class="sign-block">Адміністратор: Снитко Є.О. (підпис)</div>
      </section>

      <p class="foot">Документ сформовано автоматично в системі керування прокатом.</p>
    </main>
  </body>
</html>`;
}

function formatDate(dateValue: string) {
  return new Date(dateValue).toLocaleDateString("uk-UA");
}

function humanizeOrderError(detail: string) {
  if (detail === "Expected return time must be in the future") {
    return "Дата повернення має бути в майбутньому.";
  }
  if (detail === "Some equipment items were not found") {
    return "Частину спорядження не знайдено.";
  }
  if (detail === "Discount cannot exceed rental price") {
    return "Некоректна знижка: перевищує ціну прокату.";
  }
  if (detail.startsWith("Equipment #") && detail.endsWith("is not available")) {
    return "Обране спорядження вже недоступне. Оновіть сторінку і виберіть іншу позицію.";
  }
  return detail;
}

function toggleEquipment(id: number) {
  const found = equipmentById.value.get(id);
  if (!found || !isEquipmentSelectable(found)) {
    return;
  }
  if (selectedEquipmentIds.value.includes(id)) {
    selectedEquipmentIds.value = selectedEquipmentIds.value.filter((item) => item !== id);
    return;
  }
  selectedEquipmentIds.value = [...selectedEquipmentIds.value, id];
}

function nextStep() {
  if (step.value === 1 && !selectedClientId.value) {
    error.value = "Оберіть клієнта для продовження.";
    return;
  }
  if (step.value === 2 && selectedEquipmentIds.value.length === 0) {
    error.value = "Оберіть хоча б одну позицію спорядження.";
    return;
  }
  if (step.value === 3 && !expectedReturnTime.value) {
    error.value = "Оберіть дату повернення.";
    return;
  }
  error.value = "";
  if (step.value < 4) {
    step.value += 1;
  }
}

function prevStep() {
  error.value = "";
  if (step.value > 1) {
    step.value -= 1;
  }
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
        error.value = `Частину прострочених замовлень не вдалося оновити автоматично.`;
      }
    })
  );

  return hasUpdates;
}

async function loadOrders() {
  loading.value = true;
  if (!clients.value.length) {
    error.value = "";
  }
  try {
    const [clientsResponse, categoriesResponse, equipmentResponse, ordersResponse] = await Promise.all([
      http.get<Client[]>("/clients/"),
      http.get<Category[]>("/equipment/categories"),
      http.get<Equipment[]>("/equipment/"),
      http.get<RentalOrder[]>("/orders/")
    ]);
    clients.value = clientsResponse.data;
    syncScenarioStateForVisibleClients();
    categories.value = categoriesResponse.data;
    equipment.value = equipmentResponse.data;
    orders.value = ordersResponse.data;

    const hasOverdueUpdates = await syncOverdueOrders(orders.value);
    if (hasOverdueUpdates) {
      const refreshedOrders = await http.get<RentalOrder[]>("/orders/");
      orders.value = refreshedOrders.data;
    }

    if (
      !selectedClientId.value ||
      (selectedClientId.value !== null && !visibleClientIds.value.has(selectedClientId.value))
    ) {
      selectedClientId.value = visibleClients.value[0]?.id ?? null;
    }
    if (!expectedReturnTime.value) {
      const targetDate = new Date();
      targetDate.setDate(targetDate.getDate() + 3);
      expectedReturnTime.value = targetDate.toISOString().slice(0, 16);
    }
  } catch {
    error.value = "Не вдалося завантажити дані для оформлення прокату.";
  } finally {
    loading.value = false;
  }
}

async function createOrder() {
  createdOrderId.value = null;
  receiptHint.value = "";
  success.value = "";
  error.value = "";
  if (!selectedClientId.value) {
    error.value = "Спочатку оберіть клієнта.";
    step.value = 1;
    return;
  }
  if (selectedEquipmentIds.value.length === 0) {
    error.value = "Оберіть спорядження для замовлення.";
    step.value = 2;
    return;
  }
  if (!expectedReturnTime.value) {
    error.value = "Вкажіть дату повернення.";
    step.value = 3;
    return;
  }

  submitting.value = true;
  try {
    const response = await http.post<RentalOrder>("/orders/", {
      client_id: selectedClientId.value,
      expected_return_time: new Date(expectedReturnTime.value).toISOString(),
      deposit_type: depositType.value,
      items: selectedEquipmentIds.value.map((id) => ({
        equipment_id: id,
        discount_applied: 0
      }))
    });

    createdOrderId.value = response.data.id;
    success.value = `Замовлення #${String(response.data.id).padStart(3, "0")} створено успішно.`;
    scheduleSuccessHide();
    selectedEquipmentIds.value = [];
    step.value = 1;
    await loadOrders();
  } catch (caughtError) {
    const axiosError = caughtError as AxiosError<{ detail?: string }> | undefined;
    const detail = axiosError?.response?.data?.detail;
    error.value = detail ? humanizeOrderError(detail) : "Помилка створення замовлення.";
  } finally {
    submitting.value = false;
  }
}

async function printReceipt() {
  if (!createdOrderId.value || printingReceipt.value) {
    return;
  }
  const orderId = createdOrderId.value;
  error.value = "";
  receiptHint.value = "";
  printingReceipt.value = true;

  const printWindow = window.open("", "_blank", "width=820,height=900");
  if (!printWindow) {
    printingReceipt.value = false;
    error.value = "Браузер заблокував вікно друку. Дозвольте pop-up для цього сайту.";
    return;
  }

  printWindow.document.write(
    "<!doctype html><html lang='uk'><body style='font-family:Segoe UI,Arial,sans-serif;padding:24px;'>Формуємо квитанцію...</body></html>"
  );
  printWindow.document.close();

  try {
    const order = await getOrderForReceipt(orderId);
    const receiptMarkup = buildReceiptMarkup(order);
    printWindow.document.open();
    printWindow.document.write(receiptMarkup);
    printWindow.document.close();
    printWindow.focus();
    printWindow.print();
    receiptHint.value = `Квитанцію для замовлення #${String(orderId).padStart(3, "0")} підготовлено до друку.`;
    scheduleReceiptHintHide();
  } catch {
    printWindow.close();
    error.value = `Не вдалося сформувати квитанцію для замовлення #${String(orderId).padStart(3, "0")}.`;
  } finally {
    printingReceipt.value = false;
  }
}

async function transition(orderId: number, newStatus: string) {
  if (transitioningOrderId.value !== null) {
    return;
  }
  error.value = "";
  const order = orders.value.find((item) => item.id === orderId);
  if (!order) {
    error.value = `\u0417\u0430\u043c\u043e\u0432\u043b\u0435\u043d\u043d\u044f #${orderId} \u043d\u0435 \u0437\u043d\u0430\u0439\u0434\u0435\u043d\u043e \u0430\u0431\u043e \u0432\u0436\u0435 \u0432\u0438\u0434\u0430\u043b\u0435\u043d\u043e.`;
    return;
  }
  if (order && !canTransition(order, newStatus)) {
    const allowed = availableTransitions(order).map((status) => orderStatusLabel(status));
    if (allowed.length > 0) {
      error.value = `Для замовлення #${orderId} доступно: ${allowed.join(", ")}.`;
    } else {
      error.value = `Для замовлення #${orderId} немає доступних переходів.`;
    }
    return;
  }

  transitioningOrderId.value = orderId;
  try {
    await http.post(`/orders/${orderId}/transition`, { new_status: newStatus });
    await loadOrders();
  } catch (caughtError) {
    const axiosError = caughtError as AxiosError<{ detail?: string }> | undefined;
    const detail = axiosError?.response?.data?.detail;
    error.value = detail
      ? humanizeTransitionError(detail, orderId)
      : `Не вдалося змінити статус замовлення #${orderId}.`;
  } finally {
    transitioningOrderId.value = null;
  }
}

onMounted(() => {
  void loadOrders();
});

onBeforeUnmount(() => {
  if (successTimeoutId !== null) {
    window.clearTimeout(successTimeoutId);
  }
  if (receiptTimeoutId !== null) {
    window.clearTimeout(receiptTimeoutId);
  }
});
</script>

<template>
  <section class="orders-page">
    <article class="wizard panel">
      <header class="wizard-head">
        <h1>Оформлення Нового Прокату</h1>
        <p>Створіть замовлення у 4 кроки</p>
      </header>

      <div class="stepper">
        <button
          v-for="(title, index) in steps"
          :key="title"
          type="button"
          :class="['step', { active: step === index + 1, done: step > index + 1 }]"
          @click="step = index + 1"
        >
          {{ title }}
        </button>
      </div>

      <div class="wizard-grid">
        <div class="left">
          <section v-if="step === 1" class="stage panel">
            <h2>Крок 1: Клієнт</h2>
            <p>Оберіть клієнта зі списку зареєстрованих.</p>
            <select v-model.number="selectedClientId">
              <option v-for="client in visibleClients" :key="client.id" :value="client.id">
                {{ client.first_name }} {{ client.last_name }} | {{ client.phone_number }}
              </option>
            </select>
          </section>

          <section v-if="step === 2" class="stage panel">
            <h2>Крок 2: Спорядження</h2>
            <p>Відмітьте позиції для додавання в кошик.</p>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th></th>
                    <th>ID</th>
                    <th>Товар</th>
                    <th>Розмір</th>
                    <th>Доступність</th>
                    <th>Ціна / день</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="item in rentableEquipment"
                    :key="item.id"
                    :class="{
                      selected: selectedEquipmentIds.includes(item.id),
                      blocked: !isEquipmentSelectable(item)
                    }"
                  >
                    <td>
                      <input
                        type="checkbox"
                        :checked="selectedEquipmentIds.includes(item.id)"
                        :disabled="!isEquipmentSelectable(item)"
                        @change="toggleEquipment(item.id)"
                      />
                    </td>
                    <td>{{ item.id }}</td>
                    <td>
                      <span class="item-cell">
                        <CategoryIcon :category="categoryById.get(item.category_id) ?? 'Невідома категорія'" :size="18" />
                        <span>{{ item.name }}</span>
                      </span>
                    </td>
                    <td>{{ item.size ?? "-" }}</td>
                    <td>
                      <span :class="['pill', statusClass(item.current_status)]">
                        {{ equipmentStatusLabel(item.current_status) }}
                      </span>
                    </td>
                    <td>{{ Number(item.rental_cost).toFixed(0) }} грн</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <section v-if="step === 3" class="stage panel">
            <h2>Крок 3: Період</h2>
            <p>Вкажіть очікувану дату та час повернення.</p>
            <div class="period-row">
              <label>
                Повернення до:
                <input v-model="expectedReturnTime" type="datetime-local" />
              </label>
              <div class="days-badge">
                Тривалість: <strong>{{ durationDays }} дні</strong>
              </div>
            </div>
          </section>

          <section v-if="step === 4" class="stage panel">
            <h2>Крок 4: Розрахунок</h2>
            <p>Перевірте суму та підтвердіть замовлення.</p>
            <div class="summary-lines">
              <p>
                Клієнт:
                <strong>{{ selectedClient ? `${selectedClient.first_name} ${selectedClient.last_name}` : "-" }}</strong>
              </p>
              <p>Позицій: <strong>{{ selectedItems.length }}</strong></p>
              <p>Днів: <strong>{{ durationDays }}</strong></p>
              <p>Субтотал: <strong>{{ Math.round(subtotal) }} грн</strong></p>
            </div>
          </section>

          <footer class="actions">
            <button type="button" class="ghost" :disabled="step === 1" @click="prevStep">
              Назад
            </button>
            <button v-if="step < 4" type="button" class="primary" @click="nextStep">
              Далі
            </button>
            <button
              v-else
              type="button"
              class="primary"
              :disabled="submitting"
              @click="createOrder"
            >
              {{ submitting ? "Створення..." : "Підтвердити замовлення" }}
            </button>
          </footer>
        </div>

        <aside class="right panel">
          <h3>Підсумок замовлення</h3>
          <ul class="items">
            <li v-for="item in selectedItems" :key="item.id">
              <span class="item-cell">
                <CategoryIcon :category="categoryById.get(item.category_id) ?? 'Невідома категорія'" :size="16" />
                <span>{{ item.name }}</span>
              </span>
              <strong>x1</strong>
            </li>
            <li v-if="selectedItems.length === 0" class="muted">Нічого не обрано</li>
          </ul>

          <div class="calc">
            <p>Тривалість: <strong>{{ durationDays }} дні</strong></p>
            <p>Кількість: <strong>{{ selectedItems.length }}</strong></p>
            <p>Субтотал (Вартість оренди): <strong>{{ Math.round(subtotal) }} грн</strong></p>
            <p>Застава: <strong>{{ selectedDepositLabel }}</strong></p>
            <p>До сплати зараз: <strong>{{ Math.round(amountToPayNow) }} грн</strong></p>
          </div>

          <label class="deposit">
            Застава
            <select v-model="depositType">
              <option v-for="option in DEPOSIT_OPTIONS" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </label>
        </aside>
      </div>

      <p v-if="error" class="error">{{ error }}</p>
      <p v-if="success" class="success">{{ success }}</p>
      <div v-if="createdOrderId" class="receipt-actions">
        <button type="button" class="primary" :disabled="printingReceipt" @click="printReceipt">
          {{ printingReceipt ? "Формуємо квитанцію..." : "Друкувати квитанцію" }}
        </button>
      </div>
      <p v-if="receiptHint" class="success">{{ receiptHint }}</p>
    </article>

    <article class="panel active-orders">
      <header>
        <h2>Активний прокат</h2>
      </header>
      <div v-if="loading" class="loading">Завантаження...</div>
      <div v-else class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Клієнт</th>
              <th>Товар</th>
              <th>Дата</th>
              <th>Сума</th>
              <th>Застава</th>
              <th>Статус</th>
              <th>Дії</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!activeOrders.length">
              <td colspan="7" class="empty">&#1053;&#1072;&#1088;&#1072;&#1079;&#1110; &#1085;&#1077;&#1084;&#1072;&#1108; &#1072;&#1082;&#1090;&#1080;&#1074;&#1085;&#1080;&#1093; &#1087;&#1088;&#1086;&#1082;&#1072;&#1090;&#1110;&#1074;.</td>
            </tr>
            <tr v-for="order in activeOrders" :key="order.id">
              <td>{{ clientName(order.client_id) }}</td>
              <td>
                <span class="item-cell">
                  <CategoryIcon :category="categoryNameByEquipmentId(order.items[0]?.equipment_id ?? 0)" :size="18" />
                  <span>{{ orderItemLabel(order) }}</span>
                </span>
              </td>
              <td>
                <div>{{ formatDate(order.start_time) }}</div>
                <small>до {{ formatDate(order.expected_return_time) }}</small>
              </td>
              <td>
                <div class="sum-main">{{ Math.round(orderTotalWithFee(order)) }} грн</div>
                <small v-if="overdueFee(order) > 0" class="sum-overdue">
                  +{{ Math.round(overdueFee(order)) }} грн ({{ overdueDays(order) }} дн. прострочення)
                </small>
              </td>
              <td>
                <span :class="['pill', depositTypeClass(order.deposit_type)]">
                  {{ depositTypeLabel(order.deposit_type) }}
                </span>
              </td>
              <td>
                <span :class="['pill', statusClass(effectiveOrderStatus(order))]">
                  {{ orderStatusLabel(effectiveOrderStatus(order)) }}
                </span>
              </td>
              <td class="row-actions">
                <button
                  v-if="canTransition(order, 'confirmed')"
                  type="button"
                  :disabled="transitioningOrderId === order.id"
                  @click="transition(order.id, 'confirmed')"
                >
                  Підтв.
                </button>
                <button
                  v-if="canTransition(order, 'issued')"
                  type="button"
                  :disabled="transitioningOrderId === order.id"
                  @click="transition(order.id, 'issued')"
                >
                  Видати
                </button>
                <button
                  v-if="canTransition(order, 'returned')"
                  type="button"
                  :disabled="transitioningOrderId === order.id"
                  @click="transition(order.id, 'returned')"
                >
                  Поверн.
                </button>
                <span
                  v-if="!canTransition(order, 'confirmed') && !canTransition(order, 'issued') && !canTransition(order, 'returned')"
                  class="row-actions-empty"
                >
                  -
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </article>
  </section>
</template>

<style scoped>
.orders-page {
  display: grid;
  gap: 0.9rem;
}

.wizard {
  padding: 1.12rem;
}

.wizard-head p {
  margin-top: 0.3rem;
  color: var(--text-muted);
}

.stepper {
  margin-top: 0.75rem;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.35rem;
}

.step {
  border: 1px solid #cddfe8;
  border-radius: 8px;
  background: #edf6fb;
  color: #37657c;
  font-weight: 700;
  padding: 0.7rem 0.5rem;
  cursor: pointer;
}

.step.active {
  background: linear-gradient(120deg, #9cd4eb 0%, #9de3cd 100%);
  border-color: #8fc8d8;
}

.step.done {
  background: linear-gradient(120deg, #bbe2f3 0%, #c8ece2 100%);
}

.wizard-grid {
  margin-top: 0.8rem;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 0.8rem;
}

.left {
  display: grid;
  gap: 0.7rem;
}

.stage {
  padding: 1rem;
}

.stage p {
  margin: 0.3rem 0 0.65rem;
  color: var(--text-muted);
}

.stage select,
.stage input {
  width: 100%;
  border: 1px solid #c8dce6;
  border-radius: 10px;
  background: #fff;
  padding: 0.58rem;
}

.table-wrap {
  overflow: auto;
  max-height: clamp(300px, 56vh, 620px);
  scrollbar-gutter: stable;
  border-radius: 10px;
}

.table-wrap thead th {
  position: sticky;
  top: 0;
  z-index: 1;
}

table {
  width: 100%;
  border-collapse: collapse;
  background: #fff;
  border: 1px solid #cbdee7;
  border-radius: 10px;
  overflow: hidden;
}

thead {
  background: linear-gradient(100deg, #9fd3ea 0%, #b8e2ef 100%);
}

th,
td {
  border-bottom: 1px solid #e1edf2;
  padding: 0.64rem;
  text-align: left;
}

th {
  color: #1f4f64;
  font-size: 0.82rem;
}

.selected {
  background: #ebf8ff;
}

.blocked {
  opacity: 0.7;
}

.item-cell {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.period-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.7rem;
  align-items: end;
}

.days-badge {
  border: 1px solid #c6dbe4;
  border-radius: 10px;
  padding: 0.6rem 0.8rem;
  background: #f5fcff;
}

.summary-lines {
  display: grid;
  gap: 0.5rem;
}

.actions {
  display: flex;
  justify-content: space-between;
  gap: 0.6rem;
}

.actions button {
  border: none;
  border-radius: 10px;
  padding: 0.56rem 0.92rem;
  font-weight: 700;
  cursor: pointer;
}

.actions .ghost {
  border: 1px solid #c8dce5;
  background: #fff;
  color: #2e6076;
}

.actions .primary {
  color: #fff;
  background: linear-gradient(120deg, #4f8db4 0%, #44a89e 100%);
}

.right {
  padding: 1rem;
  align-self: start;
}

.right h3 {
  margin-bottom: 0.6rem;
}

.items {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 0.35rem;
}

.items li {
  display: flex;
  justify-content: space-between;
  border-bottom: 1px solid #dcebf1;
  padding-bottom: 0.28rem;
}

.items .muted {
  color: var(--text-muted);
}

.calc {
  margin-top: 0.7rem;
  display: grid;
  gap: 0.32rem;
}

.deposit {
  margin-top: 0.7rem;
  display: grid;
  gap: 0.28rem;
  font-weight: 700;
}

.receipt-actions {
  margin-top: 0.5rem;
}

.receipt-actions .primary {
  border: none;
  border-radius: 10px;
  padding: 0.56rem 0.92rem;
  font-weight: 700;
  cursor: pointer;
  color: #fff;
  background: linear-gradient(120deg, #4f8db4 0%, #44a89e 100%);
}

.receipt-actions .primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.active-orders {
  padding: 0.9rem;
}

.active-orders h2 {
  margin-bottom: 0.65rem;
}

.sum-main {
  font-weight: 700;
}

.sum-overdue {
  color: var(--danger);
  font-weight: 700;
}

.row-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.32rem;
}

.row-actions button {
  border: none;
  border-radius: 8px;
  background: #e5f4fb;
  color: #23566d;
  font-weight: 700;
  padding: 0.3rem 0.42rem;
  cursor: pointer;
}

.row-actions button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.row-actions-empty {
  color: var(--text-muted);
  font-weight: 700;
}

.empty {
  text-align: center;
  color: var(--text-muted);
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

.loading {
  color: var(--text-muted);
}

.error {
  margin-top: 0.65rem;
  color: var(--danger);
  font-weight: 700;
}

.success {
  margin-top: 0.65rem;
  color: var(--ok);
  font-weight: 700;
}

@media (max-width: 1080px) {
  .wizard-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .stepper {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .period-row {
    grid-template-columns: 1fr;
  }
}
</style>

