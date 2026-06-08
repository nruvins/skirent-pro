<script setup lang="ts">
import type { AxiosError } from "axios";
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";

interface GoogleCredentialResponse {
  credential?: string;
}

interface GoogleAuthConfigResponse {
  enabled: boolean;
  client_id: string | null;
}

interface GoogleAccountsIdApi {
  initialize: (options: {
    client_id: string;
    callback: (response: GoogleCredentialResponse) => void;
  }) => void;
  renderButton: (
    parent: HTMLElement,
    options: {
      theme?: "outline" | "filled_blue" | "filled_black";
      size?: "large" | "medium" | "small";
      text?: "signin_with" | "signup_with" | "continue_with" | "signin";
      shape?: "rectangular" | "pill" | "circle" | "square";
      width?: number;
    }
  ) => void;
}

interface GoogleWindow {
  accounts?: {
    id?: GoogleAccountsIdApi;
  };
}

const REMEMBERED_GMAILS_STORAGE_KEY = "remembered_gmail_addresses";

const authStore = useAuthStore();
const router = useRouter();

const username = ref("");
const password = ref("");
const showPassword = ref(false);
const loading = ref(false);
const googleLoading = ref(false);
const googleClientIdLoading = ref(false);
const error = ref("");
const googleButtonHost = ref<HTMLElement | null>(null);
const configuredGoogleClientId = ref((import.meta.env.VITE_GOOGLE_CLIENT_ID ?? "").trim());
const gmailEmail = ref("");
const rememberedGmailEmails = ref<string[]>([]);
const initializedGoogleClientId = ref("");

const isBusy = computed(() => loading.value || googleLoading.value);

async function submit() {
  if (isBusy.value) {
    return;
  }
  loading.value = true;
  error.value = "";
  try {
    await authStore.login(username.value, password.value);
    await router.push({ name: "dashboard" });
  } catch (caughtError) {
    const maybeError = caughtError as AxiosError<{ detail?: string }> | undefined;
    const detail = maybeError?.response?.data?.detail;
    const message = maybeError?.message;
    error.value = detail?.trim()
      ? detail
      : message?.trim()
        ? message
        : "Помилка входу. Перевірте логін і пароль.";
  } finally {
    loading.value = false;
  }
}

function readGoogleApi(): GoogleAccountsIdApi | null {
  const googleApi = (window as unknown as { google?: GoogleWindow }).google;
  return googleApi?.accounts?.id ?? null;
}

async function loadGoogleScript() {
  if (document.querySelector('script[data-google-identity="1"]')) {
    return;
  }

  await new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.dataset.googleIdentity = "1";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Не вдалося завантажити Google Identity Services."));
    document.head.appendChild(script);
  });
}

async function handleGoogleCredential(response: GoogleCredentialResponse) {
  const credential = response.credential?.trim();
  if (!credential) {
    error.value = "Google не повернув токен для входу.";
    return;
  }

  if (isBusy.value) {
    return;
  }

  googleLoading.value = true;
  error.value = "";
  try {
    await authStore.loginWithGoogle(credential);
    await router.push({ name: "dashboard" });
  } catch (caughtError) {
    const maybeError = caughtError as AxiosError<{ detail?: string }> | undefined;
    const detail = maybeError?.response?.data?.detail;
    const message = maybeError?.message;
    error.value = detail?.trim()
      ? detail
      : message?.trim()
        ? message
        : "Не вдалося увійти через Google.";
  } finally {
    googleLoading.value = false;
  }
}

async function setupGoogleLogin() {
  const clientId = configuredGoogleClientId.value.trim();
  if (!clientId) {
    return;
  }

  try {
    await loadGoogleScript();
    const googleApi = readGoogleApi();
    if (!googleApi || !googleButtonHost.value) {
      throw new Error("Google API недоступне.");
    }

    if (initializedGoogleClientId.value !== clientId) {
      googleApi.initialize({
        client_id: clientId,
        callback: (response) => {
          void handleGoogleCredential(response);
        }
      });
      initializedGoogleClientId.value = clientId;
    }

    googleButtonHost.value.innerHTML = "";
    googleApi.renderButton(googleButtonHost.value, {
      theme: "outline",
      size: "large",
      text: "signin_with",
      shape: "rectangular",
      width: 320
    });
  } catch (caughtError) {
    const maybeError = caughtError as Error | undefined;
    error.value = maybeError?.message?.trim()
      ? maybeError.message
      : "Не вдалося ініціалізувати Google-вхід.";
  }
}

async function loadGoogleClientIdFromBackend() {
  if (configuredGoogleClientId.value.trim()) {
    return;
  }

  googleClientIdLoading.value = true;
  try {
    const response = await http.get<GoogleAuthConfigResponse>("/auth/google/config");
    const backendClientId = (response.data.client_id ?? "").trim();
    if (backendClientId) {
      configuredGoogleClientId.value = backendClientId;
    }
  } catch {
    // Keep fallback Gmail email login below.
  } finally {
    googleClientIdLoading.value = false;
  }
}

function readRememberedGmails(): string[] {
  try {
    const raw = localStorage.getItem(REMEMBERED_GMAILS_STORAGE_KEY);
    if (!raw) {
      return [];
    }
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed
      .map((item) => String(item).trim().toLowerCase())
      .filter((item) => item.endsWith("@gmail.com"));
  } catch {
    return [];
  }
}

function rememberGmail(email: string) {
  const next = [email, ...rememberedGmailEmails.value.filter((item) => item !== email)].slice(0, 8);
  rememberedGmailEmails.value = next;
  localStorage.setItem(REMEMBERED_GMAILS_STORAGE_KEY, JSON.stringify(next));
}

async function loginWithGmailEmail() {
  const email = gmailEmail.value.trim().toLowerCase();
  if (!email) {
    error.value = "Вкажіть Gmail-пошту.";
    return;
  }
  if (!/^[A-Za-z0-9._%+-]+@gmail\.com$/.test(email)) {
    error.value = "Вкажіть коректну адресу Gmail.";
    return;
  }
  if (isBusy.value) {
    return;
  }

  googleLoading.value = true;
  error.value = "";
  try {
    await authStore.loginWithGoogleEmail(email);
    rememberGmail(email);
    await router.push({ name: "dashboard" });
  } catch (caughtError) {
    const maybeError = caughtError as AxiosError<{ detail?: string }> | undefined;
    const detail = maybeError?.response?.data?.detail;
    const message = maybeError?.message;
    error.value = detail?.trim()
      ? detail
      : message?.trim()
        ? message
        : "Не вдалося увійти через Gmail.";
  } finally {
    googleLoading.value = false;
  }
}

onMounted(async () => {
  rememberedGmailEmails.value = readRememberedGmails();
  if (rememberedGmailEmails.value.length > 0) {
    gmailEmail.value = rememberedGmailEmails.value[0];
  }
  await loadGoogleClientIdFromBackend();
  await setupGoogleLogin();
});
</script>

<template>
  <main class="login-page">
    <div class="snow-grid" aria-hidden="true"></div>
    <div class="snowfall snowfall-far" aria-hidden="true"></div>
    <div class="snowfall snowfall-near" aria-hidden="true"></div>
    <div class="ridge ridge-left" aria-hidden="true"></div>
    <div class="ridge ridge-right" aria-hidden="true"></div>
    <div class="glow glow-left" aria-hidden="true"></div>
    <div class="glow glow-right" aria-hidden="true"></div>

    <section class="card panel">
      <div class="card-side-pattern pattern-left" aria-hidden="true"></div>
      <div class="card-side-pattern pattern-right" aria-hidden="true"></div>
      <div class="card-ornament" aria-hidden="true">
        <span class="ornament-line"></span>
        <span class="ornament-line"></span>
      </div>

      <div class="logo">⛷️</div>
      <h1>Skirent pro</h1>
      <p>Вхід до системи управління прокатом</p>

      <div class="mountain-scene" aria-hidden="true">
        <div class="sun-dot"></div>
        <div class="mountain mountain-back"></div>
        <div class="mountain mountain-mid"></div>
        <div class="mountain mountain-front"></div>
      </div>

      <form @submit.prevent="submit" class="form">
        <label>
          Логін
          <input v-model="username" required placeholder="admin" autocomplete="username" />
        </label>

        <label>
          Пароль
          <div class="password-field">
            <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              required
              placeholder="Введіть пароль"
              autocomplete="current-password"
            />
            <button type="button" class="toggle-password" @click="showPassword = !showPassword">
              {{ showPassword ? "Сховати" : "Показати" }}
            </button>
          </div>
        </label>

        <button :disabled="isBusy" type="submit">
          {{ loading ? "Вхід..." : "Увійти" }}
        </button>
      </form>
      <div class="oauth">
        <div class="oauth-divider">
          <span>&#1072;&#1073;&#1086;</span>
        </div>

        <div v-if="configuredGoogleClientId" ref="googleButtonHost" class="google-host"></div>

        <div v-else class="oauth-config">
          <p v-if="googleClientIdLoading" class="oauth-hint">Завантаження налаштувань Google-входу...</p>
          <template v-else>
            <p class="oauth-hint">Увійдіть через Gmail-пошту:</p>
            <div class="oauth-config-row">
              <input
                v-model="gmailEmail"
                type="email"
                list="gmail-suggestions"
                placeholder="name@gmail.com"
                autocomplete="email"
              />
              <button type="button" class="oauth-save-btn" :disabled="isBusy" @click="loginWithGmailEmail">
                {{ googleLoading ? "Вхід..." : "Увійти через Gmail" }}
              </button>
            </div>
            <datalist id="gmail-suggestions">
              <option v-for="savedEmail in rememberedGmailEmails" :key="savedEmail" :value="savedEmail" />
            </datalist>
          </template>
        </div>
      </div>

      <p v-if="error" class="error">{{ error }}</p>
    </section>
  </main>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  position: relative;
  overflow: hidden;
  padding: 1.3rem;
  background: radial-gradient(circle at 10% 0%, #9dd0ea 0%, #cbecf2 42%, #d6f4eb 100%);
}

.login-page::before {
  content: "";
  position: absolute;
  inset: auto -12% -24% -12%;
  height: 54%;
  pointer-events: none;
  background:
    radial-gradient(ellipse at 18% 62%, rgba(131, 190, 219, 0.5) 0%, rgba(131, 190, 219, 0) 58%),
    radial-gradient(ellipse at 52% 84%, rgba(120, 188, 213, 0.44) 0%, rgba(120, 188, 213, 0) 63%),
    radial-gradient(ellipse at 84% 66%, rgba(117, 203, 181, 0.38) 0%, rgba(117, 203, 181, 0) 62%);
}

.login-page::after {
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0.26;
  background-image: linear-gradient(
    125deg,
    rgba(255, 255, 255, 0) 0%,
    rgba(255, 255, 255, 0) 45%,
    rgba(255, 255, 255, 0.42) 50%,
    rgba(255, 255, 255, 0) 55%,
    rgba(255, 255, 255, 0) 100%
  );
  background-size: 360px 360px;
}

.snow-grid {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image:
    radial-gradient(rgba(255, 255, 255, 0.55) 1px, transparent 1.5px),
    radial-gradient(rgba(255, 255, 255, 0.35) 1px, transparent 1.5px);
  background-size: 24px 24px, 34px 34px;
  background-position: 0 0, 12px 14px;
  opacity: 0.42;
}

.snowfall {
  position: absolute;
  inset: -24% -12%;
  pointer-events: none;
  animation: snowfall-drift 14s ease-in-out infinite alternate;
}

.snowfall-far {
  opacity: 0.28;
  background-image:
    radial-gradient(rgba(255, 255, 255, 0.68) 1px, transparent 2px),
    radial-gradient(rgba(255, 255, 255, 0.38) 1px, transparent 2px);
  background-size: 62px 62px, 92px 92px;
  background-position: 0 0, 22px 30px;
}

.snowfall-near {
  opacity: 0.44;
  animation-duration: 9s;
  background-image:
    radial-gradient(rgba(255, 255, 255, 0.76) 1.5px, transparent 2.5px),
    radial-gradient(rgba(255, 255, 255, 0.48) 1.5px, transparent 2.5px);
  background-size: 78px 78px, 126px 126px;
  background-position: 10px 8px, 34px 42px;
}

.ridge {
  position: absolute;
  bottom: -120px;
  width: 46vw;
  height: 270px;
  border-radius: 46% 54% 0 0 / 64% 64% 0 0;
  pointer-events: none;
  opacity: 0.54;
}

.ridge-left {
  left: -8vw;
  transform: rotate(-4deg);
  background: linear-gradient(180deg, rgba(127, 184, 213, 0.62) 0%, rgba(98, 157, 190, 0.5) 100%);
}

.ridge-right {
  right: -9vw;
  transform: rotate(5deg);
  background: linear-gradient(180deg, rgba(126, 200, 183, 0.58) 0%, rgba(94, 171, 155, 0.5) 100%);
}

.glow {
  position: absolute;
  border-radius: 999px;
  pointer-events: none;
  filter: blur(12px);
}

.glow-left {
  width: 430px;
  height: 430px;
  left: -150px;
  top: -160px;
  background: radial-gradient(circle, rgba(127, 196, 232, 0.5) 0%, rgba(127, 196, 232, 0) 70%);
}

.glow-right {
  width: 500px;
  height: 500px;
  right: -190px;
  bottom: -220px;
  background: radial-gradient(circle, rgba(131, 217, 193, 0.45) 0%, rgba(131, 217, 193, 0) 70%);
}

.card {
  width: min(580px, 94vw);
  padding: 1.9rem;
  position: relative;
  overflow: hidden;
  border-radius: 18px;
  border: 1px solid rgba(178, 214, 229, 0.95);
  background:
    linear-gradient(
      170deg,
      rgba(255, 255, 255, 0.92) 0%,
      rgba(244, 253, 255, 0.9) 52%,
      rgba(235, 252, 247, 0.92) 100%
    );
  box-shadow: 0 16px 42px rgba(34, 84, 109, 0.16);
}

.card-side-pattern {
  position: absolute;
  top: 34%;
  width: 108px;
  height: 226px;
  border-radius: 999px;
  pointer-events: none;
  opacity: 0.42;
  background:
    repeating-linear-gradient(
      180deg,
      rgba(140, 197, 221, 0.24) 0px,
      rgba(140, 197, 221, 0.24) 12px,
      rgba(255, 255, 255, 0) 12px,
      rgba(255, 255, 255, 0) 24px
    ),
    radial-gradient(circle at 30% 30%, rgba(255, 255, 255, 0.65) 0%, rgba(255, 255, 255, 0) 68%);
}

.pattern-left {
  left: -70px;
  transform: rotate(-11deg);
}

.pattern-right {
  right: -72px;
  transform: rotate(12deg);
}

.card::before {
  content: "";
  position: absolute;
  inset: 0 0 auto 0;
  height: 5px;
  background: linear-gradient(120deg, #5fa6cb 0%, #58b8a9 100%);
}

.card-ornament {
  position: absolute;
  top: 0.78rem;
  right: 0.9rem;
  display: grid;
  gap: 0.28rem;
  opacity: 0.52;
}

.ornament-line {
  display: block;
  width: 92px;
  height: 9px;
  border-radius: 999px;
  border: 1px solid rgba(77, 132, 160, 0.28);
  background: linear-gradient(90deg, rgba(177, 227, 245, 0.7) 0%, rgba(177, 241, 222, 0.7) 100%);
}

.logo {
  width: 66px;
  height: 66px;
  border-radius: 16px;
  display: grid;
  place-items: center;
  font-size: 1.55rem;
  background: linear-gradient(120deg, #c8e8f6 0%, #bcf1e4 100%);
  border: 1px solid #b2d6e5;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.35);
  margin-bottom: 0.95rem;
}

h1 {
  font-size: 1.65rem;
  letter-spacing: 0.01em;
}

p {
  margin-top: 0.32rem;
  color: var(--text-muted);
}

.mountain-scene {
  position: relative;
  margin-top: 1.02rem;
  height: 112px;
  border: 1px solid rgba(170, 208, 224, 0.82);
  border-radius: 14px;
  overflow: hidden;
  background:
    radial-gradient(circle at 80% 22%, rgba(255, 255, 255, 0.75) 0%, rgba(255, 255, 255, 0) 24%),
    linear-gradient(180deg, rgba(228, 246, 255, 0.9) 0%, rgba(206, 239, 233, 0.9) 100%);
}

.sun-dot {
  position: absolute;
  top: 12px;
  right: 20px;
  width: 14px;
  height: 14px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 0 0 6px rgba(255, 255, 255, 0.2);
}

.mountain {
  position: absolute;
  bottom: -1px;
  clip-path: polygon(50% 0%, 0% 100%, 100% 100%);
}

.mountain-back {
  left: 6%;
  width: 44%;
  height: 62px;
  background: linear-gradient(180deg, rgba(133, 188, 214, 0.9) 0%, rgba(103, 159, 189, 0.95) 100%);
}

.mountain-mid {
  left: 31%;
  width: 48%;
  height: 76px;
  background: linear-gradient(180deg, rgba(110, 173, 203, 0.95) 0%, rgba(83, 141, 172, 0.98) 100%);
}

.mountain-front {
  left: 58%;
  width: 40%;
  height: 56px;
  background: linear-gradient(180deg, rgba(96, 177, 165, 0.93) 0%, rgba(71, 154, 141, 0.98) 100%);
}

.form {
  margin-top: 1.35rem;
  display: grid;
  gap: 1.06rem;
}

label {
  display: grid;
  gap: 0.42rem;
  font-size: 0.95rem;
}

input {
  border: 1px solid #bdd5e2;
  border-radius: 12px;
  padding: 0.72rem 0.74rem;
  background: rgba(255, 255, 255, 0.9);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

input:focus {
  outline: none;
  border-color: #75abc9;
  box-shadow: 0 0 0 3px rgba(120, 184, 217, 0.2);
}

.password-field {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.45rem;
  align-items: center;
}

.password-field input {
  width: 100%;
}

.toggle-password {
  border: 1px solid #bdd5e2;
  border-radius: 12px;
  padding: 0.64rem 0.8rem;
  background: linear-gradient(120deg, #ffffff 0%, #f1fbff 100%);
  color: #2c5f78;
  font-weight: 700;
  cursor: pointer;
}

button[type="submit"] {
  border: none;
  border-radius: 12px;
  padding: 0.78rem 1rem;
  background: linear-gradient(120deg, #4f8db4 0%, #44a89e 100%);
  color: #fff;
  font-weight: 700;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease, opacity 0.18s ease;
}

button[type="submit"]:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 8px 18px rgba(65, 132, 164, 0.28);
}

button[type="submit"]:disabled {
  opacity: 0.72;
  cursor: not-allowed;
}

.error {
  color: var(--danger);
  margin-top: 0.9rem;
  font-weight: 700;
}

.oauth {
  margin-top: 0.9rem;
}

.oauth-divider {
  position: relative;
  text-align: center;
  margin-bottom: 0.65rem;
}

.oauth-divider::before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: 50%;
  border-top: 1px solid #c9dde6;
}

.oauth-divider span {
  position: relative;
  padding: 0 0.55rem;
  background: rgba(247, 252, 255, 0.92);
  color: #4f7284;
  font-size: 0.85rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.google-host {
  display: flex;
  justify-content: center;
}

.oauth-hint {
  margin-top: 0.2rem;
  color: #5d7f90;
  font-size: 0.82rem;
  text-align: center;
}


.oauth-config {
  display: grid;
  gap: 0.5rem;
}

.oauth-config-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 0.45rem;
}

.oauth-config-row input {
  border: 1px solid #bdd5e2;
  border-radius: 10px;
  padding: 0.62rem 0.68rem;
  background: rgba(255, 255, 255, 0.95);
}

.oauth-save-btn {
  border: 1px solid #bfd8e4;
  border-radius: 10px;
  padding: 0.6rem 0.8rem;
  background: linear-gradient(120deg, #ffffff 0%, #f1fbff 100%);
  color: #2c5f78;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}

.oauth-save-btn:hover {
  background: linear-gradient(120deg, #f4fdff 0%, #e8f7fc 100%);
}

.oauth-save-btn:disabled {
  opacity: 0.72;
  cursor: not-allowed;
}

@keyframes snowfall-drift {
  from {
    transform: translateY(-12px);
  }
  to {
    transform: translateY(12px);
  }
}

@media (max-width: 900px) {
  .ridge {
    height: 210px;
    width: 60vw;
    opacity: 0.46;
  }

  .card-side-pattern {
    display: none;
  }

  .card {
    width: min(560px, 95vw);
  }
}

@media (max-width: 560px) {
  .card {
    width: min(540px, 96vw);
    padding: 1.35rem;
  }

  .card-ornament {
    right: 0.65rem;
  }

  .ornament-line {
    width: 74px;
  }

  .mountain-scene {
    height: 100px;
  }

  .snowfall-near {
    opacity: 0.34;
  }
}
</style>
