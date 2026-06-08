export type EquipmentCategoryKey = "Лижі" | "Сноуборди" | "Шоломи" | "Черевики";

export interface CategoryDictionaryEntry {
  category: EquipmentCategoryKey;
  brands: string[];
}

export interface PopularEquipmentEntry {
  category: EquipmentCategoryKey;
  brand: string;
  model: string;
  size: string;
  price: number;
}

export const CATEGORY_DICTIONARY: CategoryDictionaryEntry[] = [
  {
    category: "Лижі",
    brands: ["Atomic", "Salomon", "Rossignol", "Head"]
  },
  {
    category: "Сноуборди",
    brands: ["Burton", "K2", "Jones", "Nitro"]
  },
  {
    category: "Шоломи",
    brands: ["Smith", "Giro", "Oakley"]
  },
  {
    category: "Черевики",
    brands: ["Salomon", "Burton", "Rossignol"]
  }
];

export const POPULAR_EQUIPMENT: PopularEquipmentEntry[] = [
  { category: "Лижі", brand: "Atomic", model: "Atomic Redster", size: "168", price: 320 },
  { category: "Лижі", brand: "Salomon", model: "Salomon S/Max", size: "170", price: 350 },
  { category: "Лижі", brand: "Rossignol", model: "Rossignol Hero", size: "172", price: 400 },
  { category: "Лижі", brand: "Head", model: "Head Supershape", size: "175", price: 450 },
  { category: "Сноуборди", brand: "Burton", model: "Burton Process", size: "155", price: 330 },
  { category: "Сноуборди", brand: "K2", model: "K2 Raygun", size: "157", price: 360 },
  { category: "Сноуборди", brand: "Jones", model: "Jones Frontier", size: "156", price: 420 },
  { category: "Сноуборди", brand: "Nitro", model: "Nitro Team", size: "158", price: 480 },
  { category: "Шоломи", brand: "Smith", model: "Smith Mission", size: "L", price: 80 },
  { category: "Шоломи", brand: "Giro", model: "Giro Ledge", size: "M", price: 100 },
  { category: "Шоломи", brand: "Oakley", model: "Oakley MOD1", size: "L", price: 150 },
  { category: "Черевики", brand: "Salomon", model: "Salomon S/Pro", size: "42", price: 170 },
  { category: "Черевики", brand: "Burton", model: "Burton Moto", size: "43", price: 220 },
  { category: "Черевики", brand: "Rossignol", model: "Rossignol Track", size: "42", price: 180 }
];

const CATEGORY_ALIASES: Record<string, EquipmentCategoryKey> = {
  "лижі": "Лижі",
  skis: "Лижі",
  ski: "Лижі",
  "сноуборди": "Сноуборди",
  snowboards: "Сноуборди",
  snowboard: "Сноуборди",
  "шоломи": "Шоломи",
  helmets: "Шоломи",
  helmet: "Шоломи",
  "черевики": "Черевики",
  boots: "Черевики",
  boot: "Черевики"
};

export function normalizeCategoryName(rawCategoryName: string): EquipmentCategoryKey | null {
  const normalized = rawCategoryName.trim().toLowerCase();
  return CATEGORY_ALIASES[normalized] ?? null;
}

export function brandsByCategoryName(rawCategoryName: string): string[] {
  const normalized = normalizeCategoryName(rawCategoryName);
  if (!normalized) {
    return [];
  }
  const dictionaryEntry = CATEGORY_DICTIONARY.find((entry) => entry.category === normalized);
  return dictionaryEntry?.brands ?? [];
}

