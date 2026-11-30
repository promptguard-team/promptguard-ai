<script setup lang="ts">
import { EMPTY_VALUE, formatCount } from '@/format';

defineProps<{
  label: string;
  value: number | null;
  /** Pre-formatted secondary line, e.g. "25% wszystkich". */
  share?: string;
  icon: string;
  color: string;
  loading: boolean;
}>();
</script>

<template>
  <q-card flat bordered class="kpi full-height">
    <q-card-section class="kpi__body">
      <div class="kpi__label text-muted">
        <q-icon :name="icon" :color="color" size="18px" aria-hidden="true" />
        <span>{{ label }}</span>
      </div>
      <q-skeleton v-if="loading" type="text" width="72px" class="kpi__value" />
      <template v-else>
        <div class="kpi__value tabular" data-test="kpi-value">
          {{ value === null ? EMPTY_VALUE : formatCount(value) }}
        </div>
        <div v-if="share" class="kpi__share text-muted tabular" data-test="kpi-share">
          {{ share }}
        </div>
      </template>
    </q-card-section>
  </q-card>
</template>

<style scoped lang="sass">
.kpi__body
  display: flex
  flex-direction: column
  gap: 6px
  padding: 16px 20px 18px

.kpi__label
  display: flex
  align-items: center
  gap: 8px
  font-size: 13px
  font-weight: 500

.kpi__value
  font-size: 30px
  font-weight: 600
  line-height: 1.1
  letter-spacing: -0.02em

.kpi__share
  font-size: 12px
</style>
