<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import logoUrl from '@/assets/logo.svg';
import type { Conversation } from '@/stores/types';

const props = defineProps<{
  conversations: Conversation[];
  activeId: string | null;
  userEmail: string;
  dark: boolean;
}>();

const emit = defineEmits<{
  create: [];
  select: [id: string];
  remove: [id: string];
  toggleTheme: [];
  logout: [];
}>();

const { t } = useI18n();

const initial = computed(() => props.userEmail.charAt(0).toUpperCase());
</script>

<template>
  <div class="drawer column no-wrap full-height">
    <div class="drawer__brand" data-test="drawer-brand">
      <span class="brand-mark" aria-hidden="true"><img :src="logoUrl" alt="" /></span>
      <span>{{ t('app.name') }}</span>
    </div>

    <div class="q-px-sm q-pb-sm">
      <q-btn
        flat
        no-caps
        align="left"
        class="full-width drawer__new"
        icon="add"
        :label="t('drawer.newChat')"
        @click="emit('create')"
      />
    </div>

    <!-- The content is absolutely positioned and would grow with a long title; pin its width. -->
    <q-scroll-area
      class="col"
      :content-style="{ width: '100%' }"
      :content-active-style="{ width: '100%' }"
    >
      <q-list padding>
        <q-item-label header class="text-muted drawer__header">{{
          t('drawer.conversations')
        }}</q-item-label>
        <q-item v-if="conversations.length === 0" class="text-muted">
          <q-item-section>{{ t('drawer.empty') }}</q-item-section>
        </q-item>
        <q-item
          v-for="conversation in conversations"
          :key="conversation.id"
          clickable
          :active="conversation.id === activeId"
          active-class="drawer__item--active"
          class="drawer__item"
          @click="emit('select', conversation.id)"
        >
          <q-item-section>
            <q-item-label lines="1">{{ conversation.title || t('drawer.untitled') }}</q-item-label>
          </q-item-section>
          <q-item-section side>
            <q-btn
              flat
              dense
              round
              size="sm"
              icon="more_horiz"
              :aria-label="t('drawer.more')"
              @click.stop
            >
              <q-menu auto-close>
                <q-list dense>
                  <q-item clickable @click="emit('remove', conversation.id)">
                    <q-item-section avatar>
                      <q-icon name="delete_outline" size="18px" />
                    </q-item-section>
                    <q-item-section>{{ t('drawer.delete') }}</q-item-section>
                  </q-item>
                </q-list>
              </q-menu>
            </q-btn>
          </q-item-section>
        </q-item>
      </q-list>
    </q-scroll-area>

    <div class="drawer__account" data-test="drawer-account">
      <span class="drawer__avatar" aria-hidden="true" data-test="account-initial">{{
        initial
      }}</span>
      <div class="col ellipsis drawer__email" :title="userEmail">{{ userEmail }}</div>
      <q-btn
        flat
        dense
        round
        :icon="dark ? 'light_mode' : 'dark_mode'"
        :aria-label="t('drawer.toggleTheme')"
        @click="emit('toggleTheme')"
      />
      <q-btn
        flat
        dense
        round
        icon="logout"
        :aria-label="t('drawer.logout')"
        @click="emit('logout')"
      />
    </div>
  </div>
</template>

<style scoped lang="sass">
.drawer__brand
  display: flex
  align-items: center
  gap: 10px
  padding: 20px 20px 16px
  font-size: 19px
  font-weight: 600
  letter-spacing: -0.01em

.drawer__account
  display: flex
  align-items: center
  gap: 8px
  min-height: 64px
  margin: 8px
  padding: 8px 6px 8px 10px
  border-radius: 12px
  transition: background-color 150ms ease-out
  &:hover,
  &:has(:focus-visible)
    background: rgba(127, 127, 127, 0.12)

.drawer__avatar
  display: inline-flex
  flex-shrink: 0
  align-items: center
  justify-content: center
  width: 38px
  height: 38px
  border-radius: 50%
  background: rgba(59, 130, 246, 0.22)
  color: #93c5fd
  font-size: 16px
  font-weight: 600
body.body--light .drawer__avatar
  color: #1d4ed8

.drawer__email
  font-size: 16px
  font-weight: 500
.drawer__new
  min-height: 44px
  padding: 0 12px
  border-radius: 10px
  font-size: 16px
  font-weight: 500

.drawer__header
  font-size: 14px
  font-weight: 600
  padding: 12px 20px 8px
  min-height: 0

.drawer__item
  min-height: 42px
  padding: 4px 6px 4px 12px
  border-radius: 10px
  margin: 1px 8px
  font-size: 16px

.drawer__item--active
  background: rgba(59, 130, 246, 0.18)
  color: inherit
</style>
