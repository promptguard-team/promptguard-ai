<script setup lang="ts">
import { computed, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useRoute, useRouter } from 'vue-router';
import { getEvent } from '@/api/audit';
import ActionBadge from '@/components/ActionBadge.vue';
import ErrorBanner from '@/components/ErrorBanner.vue';
import { useRequest } from '@/composables/useRequest';
import { formatScore, orEmpty } from '@/format';
import { formatDateTime } from '@/time/ranges';

const route = useRoute();
const router = useRouter();
const { t } = useI18n();

const id = computed(() => String(route.params.id));
const event = useRequest((signal) => getEvent(id.value, signal));
watch(id, () => void event.run(), { immediate: true });

// The gateway answers 404 for an unknown id and 422 for one that is not a UUID.
const notFound = computed(
  () => event.error?.kind === 'http' && (event.error.status === 404 || event.error.status === 422),
);

const meta = computed(() => {
  const e = event.data;
  if (!e) return [];
  return [
    { key: 'time', label: t('events.columns.time'), value: formatDateTime(e.created_at) },
    { key: 'user', label: t('events.columns.user'), value: e.user_email },
    { key: 'rule', label: t('events.columns.rule'), value: orEmpty(e.rule) },
    { key: 'mlStatus', label: t('events.columns.mlStatus'), value: t(`mlStatus.${e.ml_status}`) },
    { key: 'mlScore', label: t('events.columns.mlScore'), value: formatScore(e.ml_score) },
    { key: 'mlLabel', label: t('events.columns.mlLabel'), value: orEmpty(e.ml_label) },
    {
      key: 'modelVersion',
      label: t('events.columns.modelVersion'),
      value: orEmpty(e.ml_model_version),
    },
    {
      key: 'flagged',
      label: t('events.columns.flagged'),
      value: e.flagged ? t('events.filters.yes') : t('events.filters.no'),
    },
  ];
});

// The table links here with the list's query, so the list comes back as it was left.
function backToList(): void {
  void router.push({ name: 'events', query: route.query });
}
</script>

<template>
  <q-page padding>
    <div class="row items-center q-gutter-sm q-mb-md">
      <q-btn
        flat
        dense
        no-caps
        icon="arrow_back"
        data-test="back"
        :label="t('events.detail.back')"
        @click="backToList"
      />
      <q-space />
      <ActionBadge v-if="event.data" :action="event.data.action" />
    </div>

    <q-card v-if="notFound" flat bordered data-test="event-not-found">
      <q-card-section class="text-body1">{{ t('events.detail.notFound') }}</q-card-section>
    </q-card>
    <ErrorBanner v-else-if="event.error" @retry="event.run" />

    <template v-else-if="event.data">
      <q-card flat bordered class="q-mb-md">
        <q-card-section>
          <dl class="event-meta" data-test="event-meta">
            <div v-for="item in meta" :key="item.key" class="event-meta__item">
              <dt class="event-meta__label text-muted">{{ item.label }}</dt>
              <dd class="text-body2 tabular">{{ item.value }}</dd>
            </div>
            <div class="event-meta__item">
              <dt class="event-meta__label text-muted">{{ t('events.columns.action') }}</dt>
              <dd class="text-body2 tabular">{{ t(`actions.${event.data.action}`) }}</dd>
            </div>
          </dl>
        </q-card-section>
      </q-card>

      <q-card flat bordered class="q-mb-md">
        <q-card-section>
          <div class="section-title q-mb-sm">{{ t('events.detail.prompt') }}</div>
          <pre class="event-text" data-test="event-prompt">{{ event.data.prompt }}</pre>
        </q-card-section>
      </q-card>

      <q-card flat bordered>
        <q-card-section>
          <div class="section-title q-mb-sm">{{ t('events.detail.response') }}</div>
          <pre v-if="event.data.response !== null" class="event-text" data-test="event-response">{{
            event.data.response
          }}</pre>
          <div v-else class="text-muted text-italic" data-test="event-response">
            {{ t('events.detail.noResponse') }}
          </div>
        </q-card-section>
      </q-card>
    </template>

    <q-inner-loading :showing="event.loading" />
  </q-page>
</template>

<style scoped lang="sass">
.event-meta
  display: grid
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr))
  gap: 16px
  margin: 0

.event-meta__item
  min-width: 0

  dd
    margin: 2px 0 0
    overflow-wrap: anywhere

.event-meta__label
  font-size: 12px
  font-weight: 500

.event-text
  margin: 0
  padding: 12px 14px
  border-radius: 8px
  background: rgba(127, 127, 127, 0.1)
  font-family: inherit
  line-height: 1.6
  white-space: pre-wrap
  overflow-wrap: anywhere
</style>
