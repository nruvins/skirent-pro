<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";

import { http } from "../api/http";
import CategoryIcon from "../components/CategoryIcon.vue";
import ConfirmDialog from "../components/ConfirmDialog.vue";
import {
  CATEGORY_DICTIONARY,
  normalizeCategoryName,
  type EquipmentCategoryKey
} from "../data/equipmentDictionary";

interface Category {
  id: number;
  name: string;
}

type EquipmentStatus = "available" | "reserved" | "issued" | "maintenance";

interface Equipment {
  id: number;
  category_id: number;
  name: string;
  brand_model: string;
  size: string | null;
  rental_cost: string;
  current_status: EquipmentStatus;
  technical_condition: string;
  is_package: boolean;
}

interface SidebarCategoryOption {
  key: number | EquipmentCategoryKey;
  label: string;
}

const categories = ref<Category[]>([]);
const items = ref<Equipment[]>([]);
const loading = ref(false);
const error = ref("");
const search = ref("");
const selectedCategory = ref<number | "all" | EquipmentCategoryKey>("all");
const deletingEquipmentId = ref<number | null>(null);
const confirmDeleteOpen = ref(false);
const equipmentToDelete = ref<Equipment | null>(null);

const form = reactive({
  category_id: 0,
  name: "",
  brand_model: "",
  size: "",
  rental_cost: 350,
  technical_condition: "good",
  is_package: false,
  current_status: "available" as EquipmentStatus
});

const CATEGORY_SIZE_OPTIONS: Record<EquipmentCategoryKey, string[]> = {
  Лижі: ["140", "150", "160", "170", "180"],
  Сноуборди: ["140", "150", "160", "170"],
  Шоломи: ["S", "M", "L", "XL"],
  Черевики: ["38", "39", "40", "41", "42", "43"]
};

const CATEGORY_BASE_PRICES: Record<EquipmentCategoryKey, number> = {
  Лижі: 350,
  Сноуборди: 380,
  Шоломи: 100,
  Черевики: 200
};

const CATEGORY_PRICE_OPTIONS: Record<EquipmentCategoryKey, number[]> = {
  Лижі: [250, 300, 350, 400, 500],
  Сноуборди: [250, 320, 380, 450, 500],
  Шоломи: [50, 80, 100, 150, 200],
  Черевики: [150, 170, 200, 250, 300]
};

const categoryNameByIdMap = computed(() => {
  const map = new Map<number, string>();
  for (const category of categories.value) {
    map.set(category.id, category.name);
  }
  return map;
});

const selectedFormCategoryName = computed(() => categoryNameByIdMap.value.get(form.category_id) ?? "");
const selectedFormCategoryKey = computed(() => normalizeCategoryName(selectedFormCategoryName.value));
const selectedFormCategoryLabel = computed(
  () => selectedFormCategoryKey.value ?? selectedFormCategoryName.value
);

const availableBrands = computed(() => {
  if (!selectedFormCategoryKey.value) {
    return [];
  }
  const dictionaryEntry = CATEGORY_DICTIONARY.find(
    (entry) => entry.category === selectedFormCategoryKey.value
  );
  return dictionaryEntry?.brands ?? [];
});

const availableSizes = computed(() => {
  if (!selectedFormCategoryKey.value) {
    return [];
  }
  return CATEGORY_SIZE_OPTIONS[selectedFormCategoryKey.value] ?? [];
});

const availablePriceOptions = computed(() => {
  if (!selectedFormCategoryKey.value) {
    return [];
  }
  return CATEGORY_PRICE_OPTIONS[selectedFormCategoryKey.value] ?? [];
});

const generatedName = computed(() => {
  if (!selectedFormCategoryLabel.value || !form.brand_model) {
    return "";
  }
  return `${selectedFormCategoryLabel.value} ${form.brand_model}`;
});

const sidebarCategories = computed<SidebarCategoryOption[]>(() => {
  const result: SidebarCategoryOption[] = [];
  const seenNormalized = new Set<EquipmentCategoryKey>();

  for (const category of categories.value) {
    const normalized = normalizeCategoryName(category.name);
    if (normalized) {
      seenNormalized.add(normalized);
      result.push({ key: category.id, label: normalized });
      continue;
    }
    result.push({ key: category.id, label: category.name });
  }

  for (const dictionaryEntry of CATEGORY_DICTIONARY) {
    if (!seenNormalized.has(dictionaryEntry.category)) {
      result.push({ key: dictionaryEntry.category, label: dictionaryEntry.category });
    }
  }

  return result;
});

const filteredItems = computed(() => {
  const normalized = search.value.trim().toLowerCase();
  return items.value.filter((item) => {
    const selected = selectedCategory.value;
    const itemCategoryName = normalizeCategoryName(categoryNameById(item.category_id));
    const categoryPass =
      selected === "all" ||
      (typeof selected === "number" && item.category_id === selected) ||
      (typeof selected === "string" && itemCategoryName === selected);
    const searchPass =
      !normalized ||
      item.name.toLowerCase().includes(normalized) ||
      item.brand_model.toLowerCase().includes(normalized) ||
      String(item.id).includes(normalized);
    return categoryPass && searchPass;
  });
});

watch(
  () => form.category_id,
  () => {
    if (!availableBrands.value.length) {
      form.brand_model = "";
    } else if (!availableBrands.value.includes(form.brand_model)) {
      form.brand_model = availableBrands.value[0];
    }

    if (!availableSizes.value.length) {
      form.size = "";
    } else if (!availableSizes.value.includes(form.size)) {
      form.size = availableSizes.value[0];
    }

    if (selectedFormCategoryKey.value) {
      form.rental_cost = CATEGORY_BASE_PRICES[selectedFormCategoryKey.value];
    }
  },
  { immediate: true }
);

watch(
  () => generatedName.value,
  (name) => {
    form.name = name;
  },
  { immediate: true }
);

function categoryNameById(id: number) {
  const raw = categoryNameByIdMap.value.get(id);
  if (!raw) {
    return "Невідома категорія";
  }
  return normalizeCategoryName(raw) ?? raw;
}

function equipmentStatusLabel(status: EquipmentStatus) {
  if (status === "available") {
    return "Доступно";
  }
  if (status === "reserved") {
    return "Резерв";
  }
  if (status === "issued") {
    return "В оренді";
  }
  return "В ремонті";
}

function equipmentStatusClass(status: EquipmentStatus) {
  if (status === "available") {
    return "ok";
  }
  if (status === "maintenance") {
    return "danger";
  }
  return "warn";
}

function canToggleMaintenance(item: Equipment) {
  return item.current_status === "available" || item.current_status === "maintenance";
}

function maintenanceActionLabel(item: Equipment) {
  if (item.current_status === "maintenance") {
    return "Повернути в склад";
  }
  if (item.current_status === "available") {
    return "В ремонт";
  }
  return "Недоступно";
}

function canDeleteEquipment(item: Equipment) {
  return item.current_status === "available" || item.current_status === "maintenance";
}

function errorDetail(caughtError: unknown) {
  const maybe = caughtError as { response?: { data?: { detail?: string } } };
  return maybe.response?.data?.detail ?? null;
}

async function ensureRequiredCategories(existingCategories: Category[]): Promise<Category[]> {
  const existingNormalized = new Set<EquipmentCategoryKey>(
    existingCategories
      .map((category) => normalizeCategoryName(category.name))
      .filter((name): name is EquipmentCategoryKey => Boolean(name))
  );

  const missing = CATEGORY_DICTIONARY.map((entry) => entry.category).filter(
    (category) => !existingNormalized.has(category)
  );

  if (!missing.length) {
    return existingCategories;
  }

  await Promise.all(
    missing.map(async (categoryName) => {
      try {
        await http.post("/equipment/categories", { name: categoryName, parent_id: null });
      } catch {
        // Category may already exist under another locale spelling.
      }
    })
  );

  try {
    const refreshed = await http.get<Category[]>("/equipment/categories");
    return refreshed.data;
  } catch {
    return existingCategories;
  }
}

async function loadData() {
  loading.value = true;
  error.value = "";
  try {
    const [categoriesResponse, equipmentResponse] = await Promise.all([
      http.get<Category[]>("/equipment/categories"),
      http.get<Equipment[]>("/equipment/")
    ]);
    categories.value = await ensureRequiredCategories(categoriesResponse.data);
    items.value = equipmentResponse.data;
    if (categories.value.length && !form.category_id) {
      form.category_id = categories.value[0].id;
    }
  } catch {
    error.value = "Не вдалося завантажити дані складу.";
  } finally {
    loading.value = false;
  }
}

async function createEquipment() {
  error.value = "";
  if (!form.brand_model.trim()) {
    error.value = "Оберіть бренд зі списку для вибраної категорії.";
    return;
  }
  if (availableBrands.value.length && !availableBrands.value.includes(form.brand_model.trim())) {
    error.value = "Оберіть бренд зі списку для вибраної категорії.";
    return;
  }
  if (availableSizes.value.length && !availableSizes.value.includes(form.size)) {
    error.value = "Оберіть коректний розмір зі списку.";
    return;
  }
  if (!generatedName.value) {
    error.value = "Не вдалося сформувати назву товару.";
    return;
  }
  if (form.rental_cost <= 0) {
    error.value = "Ціна повинна бути більшою за 0.";
    return;
  }

  try {
    await http.post("/equipment/", {
      ...form,
      name: generatedName.value,
      size: form.size || null
    });
    await loadData();
    form.name = generatedName.value;
  } catch {
    error.value = "Не вдалося створити спорядження.";
  }
}

async function toggleMaintenance(item: Equipment) {
  if (!canToggleMaintenance(item)) {
    return;
  }
  error.value = "";
  const nextStatus: EquipmentStatus = item.current_status === "maintenance" ? "available" : "maintenance";
  try {
    await http.patch(`/equipment/${item.id}`, { current_status: nextStatus });
    await loadData();
  } catch {
    error.value = `Не вдалося змінити статус для позиції #${item.id}.`;
  }
}

function requestDeleteEquipment(item: Equipment) {
  if (!canDeleteEquipment(item)) {
    error.value = "Спочатку переведіть позицію в стан Доступно або В ремонті.";
    return;
  }
  equipmentToDelete.value = item;
  confirmDeleteOpen.value = true;
}

function closeDeleteDialog(force = false) {
  if (!force && deletingEquipmentId.value !== null) {
    return;
  }
  confirmDeleteOpen.value = false;
  equipmentToDelete.value = null;
}

async function deleteEquipment() {
  const item = equipmentToDelete.value;
  if (!item) {
    return;
  }
  error.value = "";
  deletingEquipmentId.value = item.id;
  try {
    await http.delete(`/equipment/${item.id}`);
    closeDeleteDialog(true);
    await loadData();
  } catch (caughtError) {
    const detail = errorDetail(caughtError);
    error.value = detail ?? `Не вдалося списати позицію #${item.id}.`;
  } finally {
    deletingEquipmentId.value = null;
  }
}

onMounted(() => {
  void loadData();
});
</script>

<template>
  <section class="equipment-page panel">
    <header class="head">
      <div>
        <h1>Склад</h1>
        <p>Категорії, пошук і швидке додавання спорядження.</p>
      </div>
      <div class="search-box">
        <i class="pi pi-search"></i>
        <input v-model="search" placeholder="Пошук..." />
      </div>
    </header>

    <p v-if="error" class="error">{{ error }}</p>
    <div v-if="loading" class="loading">Завантаження...</div>
    <div v-else>
      <div class="grid">
        <aside class="categories">
          <h3>Категорія</h3>
          <button
            :class="['cat-btn', { active: selectedCategory === 'all' }]"
            type="button"
            @click="selectedCategory = 'all'"
          >
            Всі категорії
          </button>
          <button
            v-for="category in sidebarCategories"
            :key="String(category.key)"
            :class="['cat-btn', { active: selectedCategory === category.key }]"
            type="button"
            @click="selectedCategory = category.key"
          >
            {{ category.label }}
          </button>
        </aside>

        <div class="table-block">
          <h3>Склад</h3>
          <div class="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Товар</th>
                  <th>Бренд</th>
                  <th>Розмір</th>
                  <th>Ціна</th>
                  <th>Статус</th>
                  <th>Дії</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in filteredItems" :key="item.id">
                  <td>{{ String(item.id).padStart(3, "0") }}</td>
                  <td>
                    <span class="item-title">
                      <CategoryIcon :category="categoryNameById(item.category_id)" :size="18" />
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
                <td>
                  <div class="row-actions">
                    <button
                      type="button"
                      class="repair-btn"
                      :disabled="!canToggleMaintenance(item)"
                      @click="toggleMaintenance(item)"
                    >
                      {{ maintenanceActionLabel(item) }}
                    </button>
                    <button
                      type="button"
                      class="delete-btn"
                      :disabled="!canDeleteEquipment(item) || deletingEquipmentId === item.id"
                      @click="requestDeleteEquipment(item)"
                    >
                      {{ deletingEquipmentId === item.id ? "Списання..." : "Списати" }}
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
            </table>
          </div>
        </div>
      </div>

      <form class="form-grid panel" @submit.prevent="createEquipment">
        <h3>Додати спорядження</h3>
        <div class="form-field">
          <select v-model.number="form.category_id" required>
            <option v-for="category in categories" :key="category.id" :value="category.id">
              {{ normalizeCategoryName(category.name) ?? category.name }}
            </option>
          </select>
          <small class="field-hint">Категорія</small>
        </div>

        <div class="form-field">
          <select v-model="form.brand_model" required>
            <option v-if="!availableBrands.length" disabled value="">Немає брендів для категорії</option>
            <option v-for="brand in availableBrands" :key="brand" :value="brand">
              {{ brand }}
            </option>
          </select>
          <small class="field-hint">Бренд</small>
        </div>

        <div class="form-field">
          <input
            :value="generatedName"
            class="auto-name"
            placeholder="Назва формується автоматично"
            readonly
          />
          <small class="field-hint">Назва</small>
        </div>

        <div class="form-field">
          <select v-model="form.size" required>
            <option v-if="!availableSizes.length" disabled value="">Немає доступних розмірів</option>
            <option v-for="size in availableSizes" :key="size" :value="size">
              {{ size }}
            </option>
          </select>
          <small class="field-hint">Розмір</small>
        </div>

        <div class="form-field">
          <input
            v-model.number="form.rental_cost"
            list="price-options"
            type="number"
            min="1"
            step="1"
            placeholder="Ціна"
            required
          />
          <datalist id="price-options">
            <option v-for="price in availablePriceOptions" :key="price" :value="price" />
          </datalist>
          <small class="field-hint">Ціна</small>
        </div>

        <button type="submit">Додати в склад</button>
      </form>
    </div>

    <ConfirmDialog
      :open="confirmDeleteOpen"
      title="Підтвердження списання"
      :message="
        equipmentToDelete
          ? `Списати позицію #${String(equipmentToDelete.id).padStart(3, '0')} (${equipmentToDelete.name})?`
          : ''
      "
      confirm-text="Списати"
      :loading="deletingEquipmentId !== null"
      @cancel="closeDeleteDialog"
      @confirm="deleteEquipment"
    />
  </section>
</template>

<style scoped>
.equipment-page {
  padding: 1rem;
}

.head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 0.9rem;
  margin-bottom: 0.8rem;
}

.head p {
  margin-top: 0.3rem;
  color: var(--text-muted);
}

.search-box {
  min-width: min(330px, 100%);
  display: flex;
  align-items: center;
  gap: 0.35rem;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #fff;
  color: #5d8193;
  padding: 0 0.6rem;
}

.search-box input {
  width: 100%;
  border: none;
  outline: none;
  background: transparent;
  height: 37px;
}

.grid {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 0.75rem;
}

.categories {
  border: 1px solid #cddfe7;
  border-radius: 12px;
  background: #f9feff;
  padding: 0.6rem;
  display: grid;
  align-content: start;
  gap: 0.45rem;
}

.cat-btn {
  border: 1px solid #d3e6ee;
  border-radius: 10px;
  background: #fff;
  padding: 0.52rem 0.64rem;
  text-align: left;
  color: #305f75;
  font-weight: 700;
  cursor: pointer;
}

.cat-btn.active {
  background: linear-gradient(120deg, #b6dcf0 0%, #bceadf 100%);
  border-color: #9acbd6;
}

.table-block h3 {
  margin-bottom: 0.45rem;
}

.table-block {
  min-width: 0;
}

.table-scroll {
  max-height: clamp(320px, 62vh, 680px);
  overflow: auto;
  scrollbar-gutter: stable;
  border: 1px solid #cbdee7;
  border-radius: 10px;
  background: #fff;
}

.table-scroll table {
  border: none;
  border-radius: 0;
}

.table-scroll thead th {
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
  border-bottom: 1px solid #e0edf2;
  padding: 0.58rem;
  text-align: left;
}

th {
  color: #1f4d62;
  font-size: 0.75rem;
}

tbody tr:hover {
  background: #f2fbff;
}

.item-title {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.repair-btn {
  border: 1px solid #b9d6e3;
  border-radius: 9px;
  padding: 0.3rem 0.45rem;
  background: #f7fcff;
  color: #275f77;
  font-weight: 700;
  cursor: pointer;
}

.row-actions {
  display: inline-flex;
  gap: 0.35rem;
}

.repair-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.delete-btn {
  border: 1px solid #e2b8bd;
  border-radius: 9px;
  padding: 0.3rem 0.45rem;
  background: #fff6f7;
  color: #9f4651;
  font-weight: 700;
  cursor: pointer;
}

.delete-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.form-grid {
  margin-top: 0.75rem;
  padding: 0.75rem;
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 0.55rem;
}

.form-grid h3 {
  grid-column: 1 / -1;
}

.form-grid input,
.form-grid select {
  border: 1px solid #c9dde6;
  border-radius: 9px;
  padding: 0.58rem;
  background: #fff;
}

.form-field {
  display: grid;
  gap: 0.2rem;
}

.field-hint {
  color: #547d8f;
  font-size: 0.74rem;
  font-weight: 700;
  padding-left: 0.2rem;
}

.auto-name {
  background: #eef6fb;
  color: #2a5a73;
  font-weight: 700;
}

.form-grid button {
  border: none;
  border-radius: 10px;
  padding: 0.58rem;
  color: #fff;
  font-weight: 700;
  background: linear-gradient(120deg, #4f8db4 0%, #44a89e 100%);
  cursor: pointer;
}

.error {
  color: var(--danger);
  font-weight: 600;
  margin-bottom: 0.5rem;
}

.loading {
  color: var(--text-muted);
}

@media (max-width: 1100px) {
  .form-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 920px) {
  .head {
    flex-direction: column;
    align-items: stretch;
  }

  .grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
