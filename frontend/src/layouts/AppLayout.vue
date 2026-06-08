<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";

interface EquipmentItem {
  id: number;
  current_status: "available" | "reserved" | "issued" | "maintenance";
}

interface RentalOrder {
  id: number;
  expected_return_time: string;
  status: {
    status_name: string;
  };
}

interface NotificationItem {
  id: string;
  title: string;
  description: string;
  actionText: string;
  routePath: string;
  level: "info" | "warn";
}

const authStore = useAuthStore();
const router = useRouter();
const profileName = "Снитко Є.О.";
const profileInitials = "ЄС";
const role = "Адміністратор";

const notificationsRootRef = ref<HTMLElement | null>(null);
const notificationsOpen = ref(false);
const notificationsLoading = ref(false);
const notificationsError = ref("");
const notifications = ref<NotificationItem[]>([]);
const hasUnreadNotifications = ref(false);

const showNotificationDot = computed(
  () => hasUnreadNotifications.value && notifications.value.length > 0
);

function isOrderOverdue(order: RentalOrder) {
  if (order.status.status_name === "overdue") {
    return true;
  }
  if (order.status.status_name !== "issued") {
    return false;
  }
  return new Date(order.expected_return_time).getTime() < Date.now();
}

function buildNotifications(orders: RentalOrder[], equipment: EquipmentItem[]) {
  const overdueOrdersCount = orders.filter((order) => isOrderOverdue(order)).length;
  const maintenanceCount = equipment.filter((item) => item.current_status === "maintenance").length;
  const reservedCount = equipment.filter((item) => item.current_status === "reserved").length;
  const next: NotificationItem[] = [];

  if (overdueOrdersCount > 0) {
    next.push({
      id: "overdue-orders",
      title: "Є прострочені замовлення",
      description: `${overdueOrdersCount} замовл. потребують уваги.`,
      actionText: "Перейти до прокату",
      routePath: "/orders",
      level: "warn"
    });
  }

  if (maintenanceCount > 0) {
    next.push({
      id: "maintenance-equipment",
      title: "Частина спорядження в ремонті",
      description: `${maintenanceCount} позицій недоступні для видачі.`,
      actionText: "Відкрити склад",
      routePath: "/equipment",
      level: "info"
    });
  }

  if (reservedCount > 0) {
    next.push({
      id: "reserved-equipment",
      title: "Є позиції в резерві",
      description: `${reservedCount} позицій зараз у резерві.`,
      actionText: "Переглянути склад",
      routePath: "/equipment",
      level: "info"
    });
  }

  return next;
}

async function loadNotifications() {
  notificationsLoading.value = true;
  notificationsError.value = "";
  try {
    const [ordersRes, equipmentRes] = await Promise.all([
      http.get<RentalOrder[]>("/orders/"),
      http.get<EquipmentItem[]>("/equipment/")
    ]);
    const next = buildNotifications(ordersRes.data, equipmentRes.data);
    notifications.value = next;
    if (next.length > 0 && !notificationsOpen.value) {
      hasUnreadNotifications.value = true;
    }
  } catch {
    notificationsError.value = "Не вдалося завантажити сповіщення.";
    notifications.value = [];
  } finally {
    notificationsLoading.value = false;
  }
}

function toggleNotifications() {
  notificationsOpen.value = !notificationsOpen.value;
  if (notificationsOpen.value) {
    hasUnreadNotifications.value = false;
  }
}

function openNotification(item: NotificationItem) {
  notificationsOpen.value = false;
  void router.push(item.routePath);
}

function handleOutsideClick(event: MouseEvent) {
  const root = notificationsRootRef.value;
  const target = event.target as Node | null;
  if (!root || !target) {
    return;
  }
  if (!root.contains(target)) {
    notificationsOpen.value = false;
  }
}

function logout() {
  authStore.logout();
  void router.push({ name: "login" });
}

onMounted(() => {
  void loadNotifications();
  document.addEventListener("click", handleOutsideClick);
});

onBeforeUnmount(() => {
  document.removeEventListener("click", handleOutsideClick);
});
</script>

<template>
  <div class="shell">
    <header class="topbar panel">
      <div class="brand">
        <div class="brand-logo">
          <i class="pi pi-compass"></i>
        </div>
        <div>
          <strong>Skirent pro</strong>
          <p>Пункт прокату гірськолижного спорядження</p>
        </div>
      </div>
      <div class="user-actions">
        <div ref="notificationsRootRef" class="notify-wrap">
          <button
            class="icon-btn"
            type="button"
            aria-label="Сповіщення"
            @click.stop="toggleNotifications"
          >
            <i class="pi pi-bell"></i>
            <span v-if="showNotificationDot" class="dot"></span>
          </button>

          <div v-if="notificationsOpen" class="notify-popover panel" @click.stop>
            <div class="notify-head">
              <strong>Сповіщення</strong>
              <button
                class="notify-refresh"
                type="button"
                :disabled="notificationsLoading"
                @click="loadNotifications"
              >
                {{ notificationsLoading ? "Оновлення..." : "Оновити" }}
              </button>
            </div>

            <p v-if="notificationsError" class="notify-error">{{ notificationsError }}</p>
            <ul v-else-if="notifications.length" class="notify-list">
              <li v-for="item in notifications" :key="item.id" :class="['notify-item', item.level]">
                <div>
                  <p class="notify-title">{{ item.title }}</p>
                  <p class="notify-desc">{{ item.description }}</p>
                </div>
                <button class="notify-link" type="button" @click="openNotification(item)">
                  {{ item.actionText }}
                </button>
              </li>
            </ul>
            <p v-else class="notify-empty">Нових сповіщень немає.</p>
          </div>
        </div>

        <div class="profile">
          <div class="avatar">{{ profileInitials }}</div>
          <div class="meta">
            <strong>{{ profileName }}</strong>
            <span>{{ role }}</span>
          </div>
        </div>
        <button class="logout" type="button" @click="logout">Вийти</button>
      </div>
    </header>

    <nav class="nav page-container panel">
      <RouterLink class="nav-item" to="/dashboard">
        <i class="pi pi-th-large"></i>
        Дашборд
      </RouterLink>
      <RouterLink class="nav-item" to="/equipment">
        <i class="pi pi-box"></i>
        Склад
      </RouterLink>
      <RouterLink class="nav-item" to="/clients">
        <i class="pi pi-users"></i>
        Клієнти
      </RouterLink>
      <RouterLink class="nav-item" to="/orders">
        <i class="pi pi-shopping-bag"></i>
        Оформлення прокату
      </RouterLink>
    </nav>

    <main class="page-container content">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.shell {
  min-height: 100vh;
  padding: 0.4rem;
}

.topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1.4rem;
  padding: 0.95rem 1.5rem;
  background: linear-gradient(100deg, #8fc4e3 0%, #8ebcdf 45%, #8ad8c5 100%);
  border-color: #9bcadd;
}

.brand {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}

.brand strong {
  display: block;
  font-family: "Exo 2", sans-serif;
  font-size: 1.35rem;
}

.brand p {
  color: #2d5f75;
  font-size: 0.82rem;
}

.brand-logo {
  width: 50px;
  height: 50px;
  border-radius: 10px;
  background: linear-gradient(140deg, #d8f4fe 0%, #b6ece3 100%);
  display: grid;
  place-items: center;
  color: #21526b;
  font-size: 1.45rem;
  border: 1px solid rgba(56, 103, 136, 0.3);
}

.user-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.notify-wrap {
  position: relative;
}

.icon-btn {
  width: 44px;
  height: 44px;
  border-radius: 9px;
  border: 1px solid rgba(16, 61, 89, 0.2);
  background: #e8f7ff;
  color: #276683;
  cursor: pointer;
  position: relative;
}

.icon-btn:hover {
  background: #dbf1fc;
}

.dot {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #d83d4f;
}

.notify-popover {
  position: absolute;
  top: calc(100% + 0.45rem);
  right: 0;
  width: min(360px, 86vw);
  padding: 0.65rem;
  z-index: 20;
}

.notify-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
  margin-bottom: 0.45rem;
}

.notify-refresh {
  border: 1px solid #b8d4e1;
  border-radius: 8px;
  background: #f5fcff;
  color: #2f5f77;
  font-weight: 700;
  font-size: 0.74rem;
  padding: 0.24rem 0.48rem;
  cursor: pointer;
}

.notify-refresh:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.notify-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.45rem;
  max-height: 285px;
  overflow: auto;
}

.notify-item {
  border: 1px solid #cadee8;
  border-radius: 10px;
  background: #fff;
  padding: 0.52rem;
  display: grid;
  gap: 0.38rem;
}

.notify-item.warn {
  border-color: #efd39b;
  background: #fffaf0;
}

.notify-item.info {
  border-color: #cadfea;
  background: #f8fdff;
}

.notify-title {
  font-weight: 800;
  color: #1f4e62;
}

.notify-desc {
  margin-top: 0.18rem;
  color: #436b7c;
  font-size: 0.82rem;
}

.notify-link {
  justify-self: start;
  border: none;
  border-radius: 8px;
  background: linear-gradient(120deg, #5f9fc3 0%, #54b5a7 100%);
  color: #fff;
  font-weight: 700;
  padding: 0.3rem 0.55rem;
  cursor: pointer;
}

.notify-error {
  color: var(--danger);
  font-weight: 700;
  font-size: 0.85rem;
}

.notify-empty {
  color: #4e7485;
  font-size: 0.86rem;
}

.profile {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  background: rgba(235, 250, 255, 0.7);
  border: 1px solid rgba(16, 61, 89, 0.16);
  border-radius: 999px;
  padding: 0.3rem 0.7rem 0.3rem 0.3rem;
}

.avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  font-weight: 800;
  color: #fff;
  background: linear-gradient(135deg, #6cb5d9 0%, #5db9b4 100%);
}

.meta {
  display: flex;
  flex-direction: column;
  line-height: 1.06;
}

.meta strong {
  font-size: 0.95rem;
}

.meta span {
  font-size: 0.82rem;
  text-transform: capitalize;
  color: #29556a;
}

.logout {
  border: none;
  border-radius: 999px;
  padding: 0.6rem 0.95rem;
  color: #fff;
  font-weight: 700;
  background: linear-gradient(130deg, #407ca2 0%, #2f8e97 100%);
  cursor: pointer;
}

.nav {
  display: flex;
  flex-wrap: wrap;
  gap: 0.7rem;
  margin-top: 0.85rem;
  padding: 0.72rem;
  background: linear-gradient(180deg, #f8fcfe 0%, #eef8fb 100%);
}

.nav-item {
  min-width: 220px;
  border-radius: 10px;
  padding: 0.75rem 0.95rem;
  border: 1px solid transparent;
  color: #2f5a6f;
  font-weight: 700;
  font-size: 0.9rem;
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}

.nav-item.router-link-active {
  background: linear-gradient(130deg, #b4dff4 0%, #aee8dd 100%);
  border-color: #93c8d4;
  color: #143f52;
}

.content {
  margin-top: 1.15rem;
  font-size: 0.96rem;
}

@media (max-width: 900px) {
  .shell {
    padding: 0.4rem;
  }

  .topbar {
    flex-direction: column;
    align-items: stretch;
  }

  .user-actions {
    justify-content: space-between;
  }

  .notify-popover {
    right: auto;
    left: 0;
  }

  .nav-item {
    min-width: 140px;
    flex: 1 1 46%;
  }
}
</style>
