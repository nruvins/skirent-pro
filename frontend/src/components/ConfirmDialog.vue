<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    open: boolean;
    title: string;
    message: string;
    confirmText?: string;
    cancelText?: string;
    loading?: boolean;
  }>(),
  {
    confirmText: "Підтвердити",
    cancelText: "Скасувати",
    loading: false
  }
);

const emit = defineEmits<{
  (event: "confirm"): void;
  (event: "cancel"): void;
}>();

function onBackdropClick(event: MouseEvent) {
  if (event.target === event.currentTarget && !props.loading) {
    emit("cancel");
  }
}
</script>

<template>
  <div v-if="open" class="confirm-overlay" @click="onBackdropClick">
    <article class="confirm-card panel">
      <header class="confirm-head">
        <h3>{{ title }}</h3>
      </header>
      <p class="confirm-message">{{ message }}</p>
      <footer class="confirm-actions">
        <button type="button" class="ghost" :disabled="loading" @click="emit('cancel')">
          {{ cancelText }}
        </button>
        <button type="button" class="danger" :disabled="loading" @click="emit('confirm')">
          {{ loading ? "Виконується..." : confirmText }}
        </button>
      </footer>
    </article>
  </div>
</template>

<style scoped>
.confirm-overlay {
  position: fixed;
  inset: 0;
  background: rgba(8, 27, 39, 0.45);
  display: grid;
  place-items: center;
  padding: 1rem;
  z-index: 90;
}

.confirm-card {
  width: min(100%, 460px);
  padding: 0.95rem;
}

.confirm-head h3 {
  font-family: "Exo 2", sans-serif;
}

.confirm-message {
  margin-top: 0.55rem;
  color: #335d70;
  line-height: 1.35;
}

.confirm-actions {
  margin-top: 0.85rem;
  display: flex;
  justify-content: flex-end;
  gap: 0.55rem;
}

.confirm-actions button {
  border: none;
  border-radius: 10px;
  padding: 0.52rem 0.86rem;
  font-weight: 800;
  cursor: pointer;
}

.confirm-actions .ghost {
  border: 1px solid #c3d8e2;
  background: #fff;
  color: #2e647b;
}

.confirm-actions .danger {
  color: #fff;
  background: linear-gradient(120deg, #cb5e68 0%, #b24d58 100%);
}

.confirm-actions button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
</style>
