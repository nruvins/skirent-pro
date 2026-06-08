import { createRouter, createWebHistory } from "vue-router";

import AppLayout from "../layouts/AppLayout.vue";
import ClientsView from "../views/ClientsView.vue";
import DashboardView from "../views/DashboardView.vue";
import EquipmentView from "../views/EquipmentView.vue";
import LoginView from "../views/LoginView.vue";
import OrdersView from "../views/OrdersView.vue";
import { useAuthStore } from "../stores/auth";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/login",
      name: "login",
      component: LoginView,
      meta: { requiresAuth: false }
    },
    {
      path: "/",
      component: AppLayout,
      meta: { requiresAuth: true },
      children: [
        { path: "", redirect: "/dashboard" },
        { path: "dashboard", name: "dashboard", component: DashboardView },
        { path: "equipment", name: "equipment", component: EquipmentView },
        { path: "clients", name: "clients", component: ClientsView },
        { path: "orders", name: "orders", component: OrdersView }
      ]
    }
  ]
});

let initialized = false;

router.beforeEach(async (to) => {
  const authStore = useAuthStore();

  if (!initialized) {
    initialized = true;
    await authStore.initAuth();
  }

  if (to.meta.requiresAuth && !authStore.isAuthenticated) {
    return { name: "login" };
  }

  if (to.name === "login" && authStore.isAuthenticated) {
    return { name: "dashboard" };
  }

  return true;
});

export default router;
