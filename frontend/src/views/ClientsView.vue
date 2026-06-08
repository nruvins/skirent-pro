<script setup lang="ts">
import type { AxiosError } from "axios";
import { computed, onMounted, reactive, ref } from "vue";

import { http } from "../api/http";
import ConfirmDialog from "../components/ConfirmDialog.vue";
import { hasCyrillic, isDemoClient } from "../utils/clientFilters";

interface Client {
  id: number;
  user_id: number | null;
  first_name: string;
  last_name: string;
  phone_number: string;
  document_number: string;
  address: string | null;
}

interface Equipment {
  id: number;
  name: string;
  brand_model: string;
}

interface RentalOrder {
  id: number;
  client_id: number;
  start_time: string;
  expected_return_time: string;
  total_amount: string;
  status: {
    status_name: string;
  };
  items: Array<{
    equipment_id: number;
    mock_item_name?: string;
  }>;
}

interface SeedClient {
  full_name: string;
  phone_number: string;
  document_number: string;
}

interface ReliabilityState {
  label: string;
  className: "ok" | "neutral" | "risk";
}

interface GenderBadge {
  kind: "male" | "female" | "unknown";
  symbol: string;
  label: string;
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

const UKRAINIAN_SEED_CLIENTS: SeedClient[] = [
  {
    full_name: "Іван Петров",
    phone_number: "+380 (67) 123-45-67",
    document_number: "АА123456"
  },
  {
    full_name: "Олена Коваленко",
    phone_number: "+380 (50) 234-56-78",
    document_number: "ВВ234567"
  },
  {
    full_name: "Андрій Шевчук",
    phone_number: "+380 (93) 345-67-89",
    document_number: "СС345678"
  },
  {
    full_name: "Марія Ткаченко",
    phone_number: "+380 (96) 456-78-90",
    document_number: "ДД456789"
  }
];


const activeStatuses = new Set(["created", "confirmed", "issued", "overdue"]);
const clients = ref<Client[]>([]);
const orders = ref<RentalOrder[]>([]);
const equipment = ref<Equipment[]>([]);
const query = ref("");
const loading = ref(false);
const submitting = ref(false);
const deletingClientId = ref<number | null>(null);
const error = ref("");
const success = ref("");

const showCreateModal = ref(false);
const showProfileModal = ref(false);
const selectedProfileId = ref<number | null>(null);
const confirmDeleteOpen = ref(false);
const pendingDeleteClient = ref<Client | null>(null);
const demoProfileBaselineClientIds = ref<Set<number>>(readNumericIdSet(DEMO_PROFILE_BASELINE_KEY));
const demoProfileCleanClientIds = ref<Set<number>>(readNumericIdSet(DEMO_PROFILE_CLEAN_KEY));
const demoProfileInitialized = ref(localStorage.getItem(DEMO_PROFILE_INIT_KEY) === "1");

const createForm = reactive({
  full_name: "",
  phone_number: "",
  document_number: ""
});

const activeByClient = computed(() => {
  const result = new Map<number, number>();
  for (const [clientId, clientOrders] of effectiveOrdersByClientId.value.entries()) {
    const activeCount = clientOrders.filter((order) => activeStatuses.has(order.status.status_name)).length;
    if (activeCount > 0) {
      result.set(clientId, activeCount);
    }
  }
  return result;
});

const equipmentById = computed(() => {
  const map = new Map<number, Equipment>();
  for (const unit of equipment.value) {
    map.set(unit.id, unit);
  }
  return map;
});

const visibleClients = computed(() =>
  clients.value
    .filter((client) => !isDemoClient(client))
    .slice()
    .sort((a, b) => a.id - b.id)
);

const clientDisplayIdMap = computed(() => {
  const map = new Map<number, number>();
  visibleClients.value.forEach((client, index) => {
    map.set(client.id, index + 1);
  });
  return map;
});

const filteredClients = computed(() => {
  const search = query.value.trim().toLowerCase();
  if (!search) {
    return visibleClients.value;
  }
  return visibleClients.value.filter((client) => {
    const fullName = `${client.first_name} ${client.last_name}`.toLowerCase();
    return (
      fullName.includes(search) ||
      client.phone_number.toLowerCase().includes(search) ||
      client.document_number.toLowerCase().includes(search)
    );
  });
});

const realOrdersByClient = computed(() => {
  const map = new Map<number, RentalOrder[]>();
  for (const order of orders.value) {
    const current = map.get(order.client_id) ?? [];
    current.push(order);
    map.set(order.client_id, current);
  }
  for (const [clientId, list] of map.entries()) {
    map.set(
      clientId,
      list.slice().sort((a, b) => new Date(b.start_time).getTime() - new Date(a.start_time).getTime())
    );
  }
  return map;
});

const scenarioOrdersByClient = computed(() => {
  const map = new Map<number, RentalOrder[]>();
  for (const client of visibleClients.value) {
    const realClientOrders = realOrdersByClient.value.get(client.id) ?? [];
    if (realClientOrders.length > 0) {
      continue;
    }
    const isBaselineClient = demoProfileBaselineClientIds.value.has(client.id);
    const isCleanClient = demoProfileCleanClientIds.value.has(client.id);
    if (!isBaselineClient || isCleanClient) {
      continue;
    }
    map.set(client.id, buildScenarioOrders(client.id));
  }
  return map;
});

const effectiveOrdersByClientId = computed(() => {
  const map = new Map<number, RentalOrder[]>();
  for (const client of visibleClients.value) {
    const realClientOrders = realOrdersByClient.value.get(client.id) ?? [];
    if (realClientOrders.length > 0) {
      map.set(client.id, realClientOrders);
      continue;
    }
    map.set(client.id, scenarioOrdersByClient.value.get(client.id) ?? []);
  }
  return map;
});

const selectedProfileClient = computed(() => {
  if (!selectedProfileId.value) {
    return null;
  }
  return visibleClients.value.find((client) => client.id === selectedProfileId.value) ?? null;
});

const selectedClientOrders = computed(() => {
  if (!selectedProfileId.value) {
    return [];
  }
  return effectiveOrdersByClientId.value.get(selectedProfileId.value) ?? [];
});

const selectedClientReliability = computed<ReliabilityState>(() => {
  if (!selectedProfileId.value) {
    return { label: "Новачок", className: "neutral" };
  }
  return reliabilityByClientId(selectedProfileId.value);
});

const selectedClientTotalOrders = computed(() => selectedClientOrders.value.length);

const selectedClientTotalSpent = computed(() =>
  selectedClientOrders.value
    .filter((order) => order.status.status_name !== "canceled")
    .reduce((sum, order) => sum + Number(order.total_amount), 0)
);

const selectedClientRegistrationDate = computed(() => {
  const currentClient = selectedProfileClient.value;
  if (!currentClient) {
    return "—";
  }
  return registrationDateByClientId(currentClient.id);
});

function initials(client: Client) {
  return `${client.first_name.charAt(0)}${client.last_name.charAt(0)}`.toUpperCase();
}

function normalizeNameValue(value: string) {
  return value.trim().toLowerCase().replace(/[`'’]/g, "");
}

function genderBadgeByName(firstName: string): GenderBadge {
  const normalized = normalizeNameValue(firstName);
  const femaleNames = new Set([
    "олена",
    "марія",
    "наталія",
    "тетяна",
    "катерина",
    "анна",
    "юлія",
    "іріна",
    "ірина",
    "софія",
    "вікторія",
    "оксана",
    "аліна",
    "лариса",
    "людмила"
  ]);
  const maleNames = new Set([
    "іван",
    "андрій",
    "петро",
    "олександр",
    "микола",
    "сергій",
    "дмитро",
    "максим",
    "віталій",
    "богдан",
    "тарас",
    "владислав",
    "євген",
    "артем",
    "роман"
  ]);

  if (femaleNames.has(normalized)) {
    return { kind: "female", symbol: "♀", label: "Жінка" };
  }
  if (maleNames.has(normalized)) {
    return { kind: "male", symbol: "♂", label: "Чоловік" };
  }

  // Basic fallback for Ukrainian names: many female names end with "а"/"я".
  if (normalized.endsWith("а") || normalized.endsWith("я")) {
    return { kind: "female", symbol: "♀", label: "Жінка" };
  }
  if (normalized.length >= 2) {
    return { kind: "male", symbol: "♂", label: "Чоловік" };
  }
  return { kind: "unknown", symbol: "•", label: "Невідомо" };
}

function splitFullName(fullName: string) {
  const normalized = fullName.trim().replace(/\s+/g, " ");
  const parts = normalized.split(" ");
  if (parts.length < 2) {
    return null;
  }
  return {
    firstName: parts[0],
    lastName: parts.slice(1).join(" ")
  };
}

function isValidUaPhone(phone: string) {
  return /^\+380\s\(\d{2}\)\s\d{3}-\d{2}-\d{2}$/.test(phone.trim());
}

function formatUaPhoneInput(rawValue: string) {
  const onlyDigits = rawValue.replace(/\D/g, "");
  let localDigits = onlyDigits;

  if (localDigits.startsWith("380")) {
    localDigits = localDigits.slice(3);
  } else if (localDigits.startsWith("0")) {
    localDigits = localDigits.slice(1);
  }

  localDigits = localDigits.slice(0, 9);

  let formatted = "+380";
  if (localDigits.length > 0) {
    formatted += ` (${localDigits.slice(0, 2)}`;
  }
  if (localDigits.length >= 2) {
    formatted += ")";
  }
  if (localDigits.length > 2) {
    formatted += ` ${localDigits.slice(2, 5)}`;
  }
  if (localDigits.length > 5) {
    formatted += `-${localDigits.slice(5, 7)}`;
  }
  if (localDigits.length > 7) {
    formatted += `-${localDigits.slice(7, 9)}`;
  }

  return formatted;
}

function handlePhoneInput(event: Event) {
  const input = event.target as HTMLInputElement;
  const formatted = formatUaPhoneInput(input.value);
  createForm.phone_number = formatted;
  if (input.value !== formatted) {
    input.value = formatted;
  }
}

function formatDate(dateValue: string) {
  return new Date(dateValue).toLocaleDateString("uk-UA");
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

function orderStatusClass(status: string) {
  if (status === "returned") {
    return "ok";
  }
  if (status === "overdue" || status === "canceled") {
    return "risk";
  }
  if (status === "issued" || status === "confirmed" || status === "created") {
    return "active";
  }
  return "neutral";
}

function orderItemsLabel(order: RentalOrder) {
  const labels = order.items
    .map((item) => {
      if (item.mock_item_name) {
        return item.mock_item_name;
      }
      const unit = equipmentById.value.get(item.equipment_id);
      return unit ? unit.name : `Спорядження #${item.equipment_id}`;
    })
    .filter(Boolean);

  if (!labels.length) {
    return "Немає позицій";
  }
  return labels.join(", ");
}

function registrationDateByClientId(clientId: number) {
  const clientOrders = (effectiveOrdersByClientId.value.get(clientId) ?? [])
    .slice()
    .sort((a, b) => new Date(a.start_time).getTime() - new Date(b.start_time).getTime());

  if (!clientOrders.length) {
    return fallbackRegistrationDateByClientId(clientId);
  }
  return formatDate(clientOrders[0].start_time);
}

function fallbackRegistrationDateByClientId(clientId: number) {
  const minDaysAgo = 21;
  const maxDaysAgo = 780;
  const span = maxDaysAgo - minDaysAgo + 1;
  const seed = (clientId * 1103515245 + 12345) >>> 0;
  const daysAgo = minDaysAgo + (seed % span);
  const fallbackDate = new Date();
  fallbackDate.setHours(12, 0, 0, 0);
  fallbackDate.setDate(fallbackDate.getDate() - daysAgo);
  return formatDate(fallbackDate.toISOString());
}

function reliabilityByClientId(clientId: number): ReliabilityState {
  const clientOrders = effectiveOrdersByClientId.value.get(clientId) ?? [];
  if (!clientOrders.length) {
    return { label: "Новачок", className: "neutral" };
  }

  const hasDebt = clientOrders.some((order) => {
    const status = order.status.status_name;
    return status === "overdue" || status === "canceled";
  });

  if (hasDebt) {
    return { label: "Чорний список / Боржник", className: "risk" };
  }

  if (clientOrders.length >= 3) {
    return { label: "Надійний", className: "ok" };
  }

  return { label: "Новачок", className: "neutral" };
}

function extractErrorDetail(caughtError: unknown) {
  const axiosError = caughtError as AxiosError<{ detail?: string }>;
  return axiosError?.response?.data?.detail ?? null;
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

function syncScenarioState(allClients: Client[]) {
  const existingClientIds = new Set(allClients.filter((client) => !isDemoClient(client)).map((client) => client.id));

  const nextCleanIds = new Set(
    Array.from(readNumericIdSet(DEMO_PROFILE_CLEAN_KEY)).filter((clientId) => existingClientIds.has(clientId))
  );
  demoProfileCleanClientIds.value = nextCleanIds;
  saveNumericIdSet(DEMO_PROFILE_CLEAN_KEY, nextCleanIds);

  if (!demoProfileInitialized.value) {
    const initialBaselineIds = new Set(
      Array.from(existingClientIds).filter((clientId) => !nextCleanIds.has(clientId))
    );
    demoProfileBaselineClientIds.value = initialBaselineIds;
    saveNumericIdSet(DEMO_PROFILE_BASELINE_KEY, initialBaselineIds);
    localStorage.setItem(DEMO_PROFILE_INIT_KEY, "1");
    demoProfileInitialized.value = true;
    return;
  }

  let nextBaselineIds = new Set(
    Array.from(readNumericIdSet(DEMO_PROFILE_BASELINE_KEY)).filter(
      (clientId) => existingClientIds.has(clientId) && !nextCleanIds.has(clientId)
    )
  );

  // Self-heal broken local state: if baseline disappeared, restore for current clients.
  if (nextBaselineIds.size === 0 && existingClientIds.size > 0) {
    nextBaselineIds = new Set(
      Array.from(existingClientIds).filter((clientId) => !nextCleanIds.has(clientId))
    );
  }

  demoProfileBaselineClientIds.value = nextBaselineIds;
  saveNumericIdSet(DEMO_PROFILE_BASELINE_KEY, nextBaselineIds);
}

function markClientAsCleanProfile(clientId: number) {
  if (!demoProfileInitialized.value) {
    localStorage.setItem(DEMO_PROFILE_INIT_KEY, "1");
    demoProfileInitialized.value = true;
  }

  const nextCleanIds = new Set(demoProfileCleanClientIds.value);
  nextCleanIds.add(clientId);
  demoProfileCleanClientIds.value = nextCleanIds;
  saveNumericIdSet(DEMO_PROFILE_CLEAN_KEY, nextCleanIds);

  if (demoProfileBaselineClientIds.value.has(clientId)) {
    const nextBaselineIds = new Set(demoProfileBaselineClientIds.value);
    nextBaselineIds.delete(clientId);
    demoProfileBaselineClientIds.value = nextBaselineIds;
    saveNumericIdSet(DEMO_PROFILE_BASELINE_KEY, nextBaselineIds);
  }
}

function buildScenarioOrders(clientId: number): RentalOrder[] {
  const pattern = DEMO_STATUS_PATTERNS[clientId % DEMO_STATUS_PATTERNS.length] ?? DEMO_STATUS_PATTERNS[0];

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
        start_time: startDate.toISOString(),
        expected_return_time: expectedReturnDate.toISOString(),
        total_amount: String(totalAmount),
        status: {
          status_name: statusName
        },
        items: [
          {
            equipment_id: 0,
            mock_item_name: itemName
          }
        ]
      };
    })
    .sort((a, b) => new Date(b.start_time).getTime() - new Date(a.start_time).getTime());
}

async function ensureUkrainianDemoClients(existingClients: Client[]): Promise<Client[]> {
  const hasUkrainian = existingClients.some((client) => hasCyrillic(`${client.first_name} ${client.last_name}`));

  if (hasUkrainian) {
    return existingClients;
  }

  const shouldSeed = existingClients.length === 0 || existingClients.some((client) => isDemoClient(client));
  if (!shouldSeed) {
    return existingClients;
  }

  const existingDocuments = new Set(existingClients.map((client) => client.document_number));

  await Promise.all(
    UKRAINIAN_SEED_CLIENTS.filter((seed) => !existingDocuments.has(seed.document_number)).map(async (seed) => {
      const parsed = splitFullName(seed.full_name);
      if (!parsed) {
        return;
      }
      try {
        await http.post("/clients/", {
          first_name: parsed.firstName,
          last_name: parsed.lastName,
          phone_number: seed.phone_number,
          document_number: seed.document_number,
          address: null,
          user_id: null
        });
      } catch {
        // Seed can already exist.
      }
    })
  );

  try {
    const refreshed = await http.get<Client[]>("/clients/");
    return refreshed.data;
  } catch {
    return existingClients;
  }
}

async function loadData() {
  loading.value = true;
  error.value = "";
  try {
    const [clientsResponse, ordersResponse, equipmentResponse] = await Promise.all([
      http.get<Client[]>("/clients/"),
      http.get<RentalOrder[]>("/orders/"),
      http.get<Equipment[]>("/equipment/")
    ]);

    clients.value = await ensureUkrainianDemoClients(clientsResponse.data);
    syncScenarioState(clients.value);
    orders.value = ordersResponse.data;
    equipment.value = equipmentResponse.data;
  } catch {
    error.value = "Не вдалося завантажити список клієнтів.";
  } finally {
    loading.value = false;
  }
}

function openCreateModal() {
  success.value = "";
  error.value = "";
  createForm.full_name = "";
  createForm.phone_number = "+380";
  createForm.document_number = "";
  showCreateModal.value = true;
}

function closeCreateModal() {
  showCreateModal.value = false;
}

async function createClient() {
  success.value = "";
  error.value = "";

  const parsedName = splitFullName(createForm.full_name);
  if (!parsedName) {
    error.value = "Вкажіть ПІБ у форматі: Ім'я Прізвище.";
    return;
  }
  if (!isValidUaPhone(createForm.phone_number)) {
    error.value = "Телефон має бути у форматі +380 (XX) XXX-XX-XX.";
    return;
  }
  if (createForm.document_number.trim().length < 5) {
    error.value = "Номер документа занадто короткий.";
    return;
  }

  submitting.value = true;
  try {
    const createdClientResponse = await http.post<Client>("/clients/", {
      user_id: null,
      first_name: parsedName.firstName,
      last_name: parsedName.lastName,
      phone_number: createForm.phone_number.trim(),
      document_number: createForm.document_number.trim(),
      address: null
    });
    markClientAsCleanProfile(createdClientResponse.data.id);

    success.value = "Клієнта успішно додано.";
    closeCreateModal();
    await loadData();
  } catch (caughtError) {
    const detail = extractErrorDetail(caughtError);
    if (detail === "Linked user not found") {
      error.value = "Пов'язаний користувач не знайдений.";
    } else {
      error.value = detail ?? "Не вдалося додати клієнта.";
    }
  } finally {
    submitting.value = false;
  }
}

function openProfile(clientId: number) {
  selectedProfileId.value = clientId;
  showProfileModal.value = true;
}

function closeProfileModal() {
  showProfileModal.value = false;
  selectedProfileId.value = null;
}

function requestDeleteClient(client: Client) {
  pendingDeleteClient.value = client;
  confirmDeleteOpen.value = true;
}

function closeDeleteDialog(force = false) {
  if (!force && deletingClientId.value !== null) {
    return;
  }
  confirmDeleteOpen.value = false;
  pendingDeleteClient.value = null;
}

async function deleteClient() {
  const client = pendingDeleteClient.value;
  if (!client) {
    return;
  }
  success.value = "";
  error.value = "";
  deletingClientId.value = client.id;
  try {
    await http.delete(`/clients/${client.id}`);
    if (selectedProfileId.value === client.id) {
      closeProfileModal();
      selectedProfileId.value = null;
    }
    success.value = "Клієнта видалено.";
    closeDeleteDialog(true);
    await loadData();
  } catch (caughtError) {
    const detail = extractErrorDetail(caughtError);
    error.value = detail ?? "Не вдалося видалити клієнта.";
  } finally {
    deletingClientId.value = null;
  }
}

onMounted(() => {
  void loadData();
});
</script>

<template>
  <section class="clients-page panel">
    <header class="title-row">
      <div class="title-block">
        <h1>Клієнти</h1>
        <p>База клієнтів, телефони та активні прокати.</p>
      </div>
      <button class="add-btn" type="button" @click="openCreateModal">+ Додати клієнта</button>
      <div class="search-box">
        <i class="pi pi-search"></i>
        <input v-model="query" type="search" placeholder="Пошук клієнта..." />
      </div>
    </header>

    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="success" class="success">{{ success }}</p>
    <div v-if="loading" class="loading">Завантаження...</div>

    <div v-else class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Клієнт</th>
            <th>Клієнт ID</th>
            <th>Ім'я</th>
            <th>Телефон</th>
            <th>Активні прокати</th>
            <th>Дії</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!filteredClients.length">
            <td colspan="6" class="empty">Клієнтів не знайдено.</td>
          </tr>
          <tr v-for="client in filteredClients" :key="client.id">
            <td>
              <span class="avatar">{{ initials(client) }}</span>
            </td>
            <td>#{{ String(clientDisplayIdMap.get(client.id) ?? client.id).padStart(3, "0") }}</td>
            <td>
              <span class="name-cell">
                <span
                  :class="['gender-icon', genderBadgeByName(client.first_name).kind]"
                  :title="genderBadgeByName(client.first_name).label"
                >
                  {{ genderBadgeByName(client.first_name).symbol }}
                </span>
                <span>{{ client.first_name }} {{ client.last_name }}</span>
              </span>
            </td>
            <td>{{ client.phone_number }}</td>
            <td>{{ activeByClient.get(client.id) ?? 0 }}</td>
            <td>
              <div class="row-actions">
                <button type="button" class="profile-link" @click="openProfile(client.id)">Профіль</button>
                <button
                  type="button"
                  class="delete-link"
                  :disabled="deletingClientId === client.id"
                  @click="requestDeleteClient(client)"
                >
                  {{ deletingClientId === client.id ? "Видалення..." : "Видалити" }}
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showCreateModal" class="modal-overlay" @click.self="closeCreateModal">
      <article class="modal panel create-modal">
        <header class="modal-header">
          <h2>Додати клієнта</h2>
          <button type="button" class="close-btn" @click="closeCreateModal">×</button>
        </header>

        <form class="modal-form" @submit.prevent="createClient">
          <label>
            ПІБ
            <input v-model="createForm.full_name" type="text" placeholder="Іван Петров" required />
          </label>

          <label>
            Телефон
            <input
              v-model="createForm.phone_number"
              type="text"
              placeholder="+380 (67) 123-45-67"
              inputmode="numeric"
              maxlength="19"
              required
              @focus="createForm.phone_number = formatUaPhoneInput(createForm.phone_number)"
              @input="handlePhoneInput"
            />
          </label>

          <label>
            Номер документа
            <input v-model="createForm.document_number" type="text" placeholder="АА123456" required />
          </label>

          <footer class="modal-actions">
            <button type="button" class="ghost" @click="closeCreateModal">Скасувати</button>
            <button type="submit" class="primary" :disabled="submitting">
              {{ submitting ? "Додавання..." : "Додати" }}
            </button>
          </footer>
        </form>
      </article>
    </div>

    <div
      v-if="showProfileModal && selectedProfileClient"
      class="modal-overlay"
      @click.self="closeProfileModal"
    >
      <article class="modal panel profile-modal">
        <header class="modal-header">
          <div>
            <h2>Профіль клієнта</h2>
            <p>
              {{ selectedProfileClient.first_name }} {{ selectedProfileClient.last_name }}
            </p>
          </div>
          <button type="button" class="close-btn" @click="closeProfileModal">×</button>
        </header>

        <section class="profile-grid">
          <div class="panel card">
            <h3>Особисті дані</h3>
            <div class="info-list">
              <p><strong>ПІБ:</strong> {{ selectedProfileClient.first_name }} {{ selectedProfileClient.last_name }}</p>
              <p><strong>Телефон:</strong> {{ selectedProfileClient.phone_number }}</p>
              <p><strong>Дата реєстрації:</strong> {{ selectedClientRegistrationDate }}</p>
              <p><strong>Документ для застави:</strong> {{ selectedProfileClient.document_number }}</p>
            </div>
          </div>

          <div class="panel card">
            <h3>Статус надійності</h3>
            <span :class="['reliability-pill', selectedClientReliability.className]">
              {{ selectedClientReliability.label }}
            </span>

            <div class="stats">
              <p><strong>Звернень:</strong> {{ selectedClientTotalOrders }}</p>
              <p><strong>Загальна сума:</strong> {{ Math.round(selectedClientTotalSpent) }} грн</p>
            </div>
          </div>
        </section>

        <section class="panel history-card">
          <h3>Історія замовлень</h3>
          <div class="table-wrap nested">
            <table>
              <thead>
                <tr>
                  <th>Товар</th>
                  <th>Дата</th>
                  <th>Статус повернення</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="!selectedClientOrders.length">
                  <td colspan="3" class="empty">Історія замовлень порожня</td>
                </tr>
                <tr v-for="order in selectedClientOrders" :key="order.id">
                  <td>{{ orderItemsLabel(order) }}</td>
                  <td>{{ formatDate(order.start_time) }}</td>
                  <td>
                    <span :class="['status-pill', orderStatusClass(order.status.status_name)]">
                      {{ orderStatusLabel(order.status.status_name) }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </article>
    </div>

    <ConfirmDialog
      :open="confirmDeleteOpen"
      title="Підтвердження видалення"
      :message="
        pendingDeleteClient
          ? `Видалити клієнта ${pendingDeleteClient.first_name} ${pendingDeleteClient.last_name} (#${String(
              clientDisplayIdMap.get(pendingDeleteClient.id) ?? pendingDeleteClient.id
            ).padStart(3, '0')})?`
          : ''
      "
      confirm-text="Видалити"
      :loading="deletingClientId !== null"
      @cancel="closeDeleteDialog"
      @confirm="deleteClient"
    />
  </section>
</template>

<style scoped>
.clients-page {
  padding: 1.35rem;
}

.title-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 0.6rem 0.9rem;
  margin-bottom: 1rem;
}

.title-row p {
  margin-top: 0.25rem;
  color: var(--text-muted);
}

.title-block {
  min-width: 0;
}

.search-box {
  grid-column: 1 / -1;
  width: 100%;
  display: flex;
  align-items: center;
  gap: 0.4rem;
  border: 1px solid var(--line);
  background: #fff;
  border-radius: 10px;
  padding: 0 0.6rem;
  color: #598295;
}

.search-box input {
  width: 100%;
  border: none;
  outline: none;
  background: transparent;
  height: 44px;
}

.add-btn {
  border: none;
  border-radius: 10px;
  padding: 0.74rem 1rem;
  color: #fff;
  font-weight: 800;
  background: linear-gradient(120deg, #4f8db4 0%, #44a89e 100%);
  cursor: pointer;
}

.table-wrap {
  overflow: auto;
  max-height: clamp(340px, 60vh, 700px);
  scrollbar-gutter: stable;
  border: 1px solid #c6dbe3;
  border-radius: 12px;
}

.table-wrap thead th {
  position: static;
}

table {
  width: 100%;
  border-collapse: collapse;
  background: #fff;
}

thead {
  background: linear-gradient(100deg, #9fd3ea 0%, #b8e2ef 100%);
}

th,
td {
  padding: 0.8rem;
  text-align: left;
  border-bottom: 1px solid #deecf1;
}

th {
  font-size: 0.92rem;
  text-transform: uppercase;
  letter-spacing: 0.2px;
  color: #1f4b5f;
}

tbody tr:hover {
  background: #f0fbff;
}

.avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: inline-grid;
  place-items: center;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(140deg, #73b7dd 0%, #5dbeb5 100%);
}

.profile-link {
  border: none;
  background: transparent;
  color: #2f7fa4;
  font-weight: 800;
  cursor: pointer;
  text-decoration: underline;
}

.delete-link {
  border: none;
  background: transparent;
  color: #ba4f5a;
  font-weight: 800;
  cursor: pointer;
  text-decoration: underline;
}

.delete-link:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.row-actions {
  display: inline-flex;
  gap: 0.45rem;
}

.name-cell {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.gender-icon {
  width: 22px;
  height: 22px;
  border-radius: 999px;
  display: inline-grid;
  place-items: center;
  font-size: 0.82rem;
  font-weight: 800;
}

.gender-icon.male {
  background: #d8ecf8;
  color: #2a6f98;
}

.gender-icon.female {
  background: #ffe2ea;
  color: #a54c6d;
}

.gender-icon.unknown {
  background: #e8edf0;
  color: #5b7483;
}

.loading {
  color: var(--text-muted);
  padding: 0.6rem 0;
}

.error {
  color: var(--danger);
  padding: 0.2rem 0 0.8rem;
  font-weight: 700;
}

.success {
  color: var(--ok);
  padding: 0.2rem 0 0.8rem;
  font-weight: 700;
}

.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(8, 27, 39, 0.45);
  display: grid;
  place-items: center;
  padding: 1rem;
  z-index: 50;
}

.modal {
  width: min(100%, 1120px);
  max-height: 92vh;
  overflow: auto;
  padding: 1.2rem;
}

.create-modal {
  width: min(100%, 620px);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.7rem;
}

.modal-header p {
  margin-top: 0.25rem;
  color: var(--text-muted);
}

.close-btn {
  border: none;
  background: #eaf4f8;
  color: #285267;
  border-radius: 8px;
  width: 34px;
  height: 34px;
  font-size: 1.35rem;
  cursor: pointer;
}

.modal-form {
  margin-top: 0.75rem;
  display: grid;
  gap: 0.65rem;
}

.modal-form label {
  display: grid;
  gap: 0.25rem;
  font-weight: 700;
  color: #214a5f;
}

.modal-form input {
  border: 1px solid #bfd7e2;
  border-radius: 10px;
  background: #fff;
  padding: 0.58rem;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.55rem;
}

.modal-actions button {
  border: none;
  border-radius: 10px;
  padding: 0.55rem 0.88rem;
  font-weight: 800;
  cursor: pointer;
}

.modal-actions .ghost {
  border: 1px solid #c3d8e2;
  background: #fff;
  color: #2e647b;
}

.modal-actions .primary {
  color: #fff;
  background: linear-gradient(120deg, #4f8db4 0%, #44a89e 100%);
}

.profile-grid {
  margin-top: 0.8rem;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.7rem;
}

.card {
  padding: 0.95rem;
}

.card h3 {
  margin-bottom: 0.55rem;
}

.info-list {
  display: grid;
  gap: 0.42rem;
}

.reliability-pill {
  display: inline-flex;
  border-radius: 999px;
  padding: 0.27rem 0.68rem;
  font-weight: 800;
  font-size: 0.8rem;
  color: #fff;
}

.reliability-pill.ok {
  background: var(--ok);
}

.reliability-pill.neutral {
  background: #7f98a6;
}

.reliability-pill.risk {
  background: var(--danger);
}

.stats {
  margin-top: 0.72rem;
  display: grid;
  gap: 0.4rem;
}

.history-card {
  margin-top: 0.8rem;
  padding: 0.95rem;
}

.history-card h3 {
  margin-bottom: 0.5rem;
}

.nested {
  border-radius: 10px;
  max-height: 360px;
}

.status-pill {
  display: inline-flex;
  border-radius: 999px;
  padding: 0.2rem 0.62rem;
  color: #fff;
  font-weight: 800;
  font-size: 0.74rem;
}

.status-pill.ok {
  background: var(--ok);
}

.status-pill.active {
  background: #2f8fb0;
}

.status-pill.neutral {
  background: #7f98a6;
}

.status-pill.risk {
  background: var(--danger);
}

.empty {
  color: var(--text-muted);
  text-align: center;
  font-weight: 700;
}

@media (max-width: 980px) {
  .profile-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .title-row {
    grid-template-columns: 1fr;
    align-items: stretch;
  }

  .search-box {
    grid-column: auto;
  }
}
</style>
