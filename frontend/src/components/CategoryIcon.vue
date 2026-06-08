<script setup lang="ts">
import { computed } from "vue";

import { normalizeCategoryName } from "../data/equipmentDictionary";

type IconKind = "skis" | "snowboard" | "helmet" | "boots" | "generic";

const props = withDefaults(
  defineProps<{
    category: string;
    size?: number;
  }>(),
  {
    size: 20
  }
);

const iconKind = computed<IconKind>(() => {
  const normalized = normalizeCategoryName(props.category);
  if (normalized === "Лижі") {
    return "skis";
  }
  if (normalized === "Сноуборди") {
    return "snowboard";
  }
  if (normalized === "Шоломи") {
    return "helmet";
  }
  if (normalized === "Черевики") {
    return "boots";
  }
  return "generic";
});

const title = computed(() => `${props.category} icon`);
</script>

<template>
  <svg
    class="category-icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.8"
    stroke-linecap="round"
    stroke-linejoin="round"
    role="img"
    aria-hidden="true"
  >
    <title>{{ title }}</title>

    <template v-if="iconKind === 'skis'">
      <path d="M6 3v18" />
      <path d="M10 3v18" />
      <path d="M6 5c0-1.2.8-2 2-2" />
      <path d="M10 5c0-1.2.8-2 2-2" />
      <path d="M14 8l6-6" />
    </template>

    <template v-else-if="iconKind === 'snowboard'">
      <path d="M4 13c0-2.8 3.6-5 8-5s8 2.2 8 5-3.6 5-8 5-8-2.2-8-5Z" />
      <path d="M8 11.5h8" />
      <circle cx="9" cy="13" r="0.8" />
      <circle cx="15" cy="13" r="0.8" />
    </template>

    <template v-else-if="iconKind === 'helmet'">
      <path d="M4 14a8 8 0 0 1 16 0v2H4v-2Z" />
      <path d="M8 16v2" />
      <path d="M16 16v2" />
      <path d="M13 18a2 2 0 0 1-2 2h-1" />
    </template>

    <template v-else-if="iconKind === 'boots'">
      <path d="M4 7h6v5l3 2h7v3H4v-3h3" />
      <path d="M6 20h10" />
    </template>

    <template v-else>
      <rect x="5" y="5" width="14" height="14" rx="2.5" />
      <path d="M9 12h6" />
      <path d="M12 9v6" />
    </template>
  </svg>
</template>

<style scoped>
.category-icon {
  color: #2a627b;
  flex-shrink: 0;
}
</style>
