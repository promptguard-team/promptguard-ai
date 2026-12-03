<script setup lang="ts">
import { useI18n } from 'vue-i18n';

const { t } = useI18n();
</script>

<template>
  <div class="empty-state">
    <h1 class="empty-state__greeting">{{ t('chat.greeting') }}</h1>
    <p class="empty-state__note text-muted">
      <q-icon name="verified_user" size="16px" aria-hidden="true" />
      <span data-test="protected">{{ t('chat.protected') }}</span>
    </p>
    <div class="empty-state__input">
      <slot />
    </div>
  </div>
</template>

<style scoped lang="sass">
.empty-state
  flex: 1
  min-height: 0
  display: flex
  flex-direction: column
  align-items: center
  justify-content: center
  justify-content: safe center
  overflow-y: auto
  padding: 16px

.empty-state__greeting
  font-size: 36px
  font-weight: 500
  line-height: 1.2
  letter-spacing: -0.01em
  margin: 0 0 8px
  text-align: center

.empty-state__note
  max-width: 36ch
  margin: 0 0 36px
  font-size: 16px
  line-height: 1.5
  text-align: center
  text-wrap: balance
  .q-icon
    margin-right: 6px
    vertical-align: -3px

.empty-state__input
  width: 100%
  max-width: 880px
</style>
