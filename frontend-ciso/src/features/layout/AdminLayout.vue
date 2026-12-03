<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import logoUrl from '@/assets/logo.svg';
import { useRoute, useRouter } from 'vue-router';
import { useQuasar } from 'quasar';
import { useAuthStore } from '@/stores/auth';
import { toggleTheme } from '@/theme';

const { t } = useI18n();
const $q = useQuasar();
const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

// With show-if-above the drawer opens itself on wide screens and starts closed on narrow ones.
const drawerOpen = ref(false);

const navItems = [
  { to: '/', icon: 'dashboard', labelKey: 'nav.dashboard', exact: true },
  { to: '/events', icon: 'list_alt', labelKey: 'nav.events', exact: false },
];

const title = computed(() => t(route.meta.titleKey ?? 'app.name'));
const email = computed(() => auth.user?.email ?? '');
const initial = computed(() => email.value.charAt(0).toUpperCase());

async function logout(): Promise<void> {
  auth.clearSession();
  await router.push('/login');
}
</script>

<template>
  <q-layout view="lHh LpR lFf">
    <q-header bordered :class="$q.dark.isActive ? 'bg-dark text-white' : 'bg-white text-dark'">
      <q-toolbar class="q-px-md" style="min-height: 56px">
        <q-btn
          flat
          round
          dense
          icon="menu"
          class="lt-md"
          :aria-label="t('layout.toggleDrawer')"
          :aria-expanded="drawerOpen"
          @click="drawerOpen = !drawerOpen"
        />
        <q-toolbar-title class="page-title" data-test="title">{{ title }}</q-toolbar-title>
      </q-toolbar>
    </q-header>

    <q-drawer
      v-model="drawerOpen"
      show-if-above
      dark
      :breakpoint="1023"
      :width="304"
      class="admin-drawer"
    >
      <div class="column no-wrap full-height">
        <div class="admin-brand">
          <span class="brand-mark" aria-hidden="true"><img :src="logoUrl" alt="" /></span>
          <span>PromptGuard <span class="text-blue-4">CISO</span></span>
        </div>
        <nav class="col" :aria-label="t('layout.navigation')">
          <q-list>
            <q-item
              v-for="item in navItems"
              :key="item.to"
              :to="item.to"
              :exact="item.exact"
              clickable
              active-class="admin-drawer__item--active"
            >
              <q-item-section avatar>
                <q-icon :name="item.icon" />
              </q-item-section>
              <q-item-section>{{ t(item.labelKey) }}</q-item-section>
            </q-item>
          </q-list>
        </nav>

        <div class="admin-account" data-test="drawer-account">
          <span class="admin-account__avatar" aria-hidden="true" data-test="account-initial">{{
            initial
          }}</span>
          <div class="col ellipsis admin-account__email" :title="email" data-test="user-email">
            {{ email }}
          </div>
          <q-btn
            flat
            round
            dense
            :icon="$q.dark.isActive ? 'light_mode' : 'dark_mode'"
            :aria-label="t('layout.toggleTheme')"
            @click="toggleTheme"
          >
            <q-tooltip>{{ t('layout.toggleTheme') }}</q-tooltip>
          </q-btn>
          <q-btn
            flat
            round
            dense
            icon="logout"
            data-test="logout"
            :aria-label="t('layout.logout')"
            @click="logout"
          >
            <q-tooltip>{{ t('layout.logout') }}</q-tooltip>
          </q-btn>
        </div>
      </div>
    </q-drawer>

    <q-page-container>
      <router-view />
    </q-page-container>
  </q-layout>
</template>
