<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import logoFullUrl from '@/assets/logo-full.png';
import { useRoute, useRouter } from 'vue-router';
import { ApiError } from '@/api/client';
import { useAuthStore } from '@/stores/auth';

const { t } = useI18n();
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const email = ref('');
const password = ref('');
const submitting = ref(false);
const error = ref<string | null>(null);

const expired = computed(() => route.query.reason === 'expired');

async function submit(): Promise<void> {
  if (submitting.value) {
    return;
  }
  error.value = null;
  submitting.value = true;
  try {
    await auth.login(email.value.trim(), password.value);
    await router.push('/');
  } catch (e) {
    error.value =
      e instanceof ApiError && e.kind === 'unauthorized'
        ? t('login.invalidCredentials')
        : t('login.genericError');
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <q-layout view="hHh lpR fFf">
    <q-page-container>
      <q-page class="flex flex-center">
        <q-card flat bordered class="login-card">
          <q-card-section class="login-card__head">
            <img :src="logoFullUrl" alt="" class="login-card__logo" />
            <h1 class="login-card__title visually-hidden">{{ t('app.name') }}</h1>
            <div class="text-body2 text-muted">{{ t('login.title') }}</div>
          </q-card-section>

          <q-card-section v-if="expired" class="q-pt-none">
            <q-banner dense rounded class="bg-grey-9 text-grey-3">{{
              t('login.sessionExpired')
            }}</q-banner>
          </q-card-section>

          <q-card-section>
            <q-form class="column q-gutter-md" @submit.prevent="submit">
              <q-input
                v-model="email"
                type="email"
                outlined
                autocomplete="username"
                :label="t('login.email')"
                :rules="[(v: string) => !!v?.trim() || t('login.required')]"
              />
              <q-input
                v-model="password"
                type="password"
                outlined
                autocomplete="current-password"
                :label="t('login.password')"
                :rules="[(v: string) => !!v || t('login.required')]"
              />
              <div v-if="error" role="alert" class="text-negative text-body2">{{ error }}</div>
              <q-btn
                type="submit"
                color="primary"
                unelevated
                no-caps
                class="login-card__submit"
                :loading="submitting"
                :label="t('login.submit')"
              />
            </q-form>
          </q-card-section>
        </q-card>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<style scoped lang="sass">
.login-card
  width: 100%
  max-width: 400px
  margin: 16px
  padding: 12px 8px

.login-card__head
  display: flex
  flex-direction: column
  align-items: center
  gap: 4px
  text-align: center

.login-card__logo
  width: 168px
  height: auto
  margin-bottom: 4px

.login-card__title
  margin: 8px 0 0
  font-size: 22px
  font-weight: 600
  line-height: 1.3
  letter-spacing: -0.01em

.visually-hidden
  position: absolute
  width: 1px
  height: 1px
  overflow: hidden
  clip-path: inset(50%)
  white-space: nowrap

.login-card__submit
  min-height: 44px
  font-weight: 600
</style>
