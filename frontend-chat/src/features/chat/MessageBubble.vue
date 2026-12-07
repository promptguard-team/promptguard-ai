<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { renderMarkdown } from '@/markdown';
import type { Message } from '@/stores/types';

const props = withDefaults(defineProps<{ message: Message; canRetry?: boolean }>(), {
  canRetry: true,
});
const emit = defineEmits<{ retry: [] }>();

const { t } = useI18n();

const html = computed(() =>
  props.message.role === 'assistant' && props.message.status === 'ok'
    ? renderMarkdown(props.message.text)
    : '',
);

const ERROR_COPY_KEYS: Partial<Record<NonNullable<Message['errorKind']>, string>> = {
  provider: 'chat.providerUnavailable',
  classifier: 'chat.classifierUnavailable',
};

const errorCopy = computed(() =>
  t(ERROR_COPY_KEYS[props.message.errorKind ?? 'network'] ?? 'chat.networkError'),
);
</script>

<template>
  <div class="message" :class="`message--${message.role}`">
    <template v-if="message.role === 'user'">
      <div
        class="message__bubble"
        :class="{ 'message__bubble--blocked': message.status === 'blocked' }"
      >
        <div class="message__text">{{ message.text }}</div>
      </div>
      <div v-if="message.status === 'blocked'" class="message__note message__note--warning">
        <q-icon name="shield" size="16px" />
        <span>{{ t('chat.promptBlocked') }}</span>
      </div>
    </template>

    <template v-else>
      <div
        v-if="message.status === 'sending'"
        data-test="typing"
        class="message__typing"
        role="status"
        :aria-label="t('chat.thinking')"
      >
        <span aria-hidden="true" /><span aria-hidden="true" /><span aria-hidden="true" />
      </div>
      <!-- Sanitised by renderMarkdown (src/markdown.ts); v-html is safe here. -->
      <div v-else-if="message.status === 'ok'" class="markdown" v-html="html" />
      <div v-else-if="message.status === 'blocked'" class="message__note message__note--warning">
        <q-icon name="shield" size="16px" />
        <span>{{ t('chat.responseBlocked') }}</span>
      </div>
      <div v-else class="message__note message__note--negative">
        <q-icon name="error_outline" size="16px" />
        <span>{{ errorCopy }}</span>
        <q-btn
          v-if="canRetry"
          data-test="retry"
          flat
          dense
          no-caps
          size="sm"
          :label="t('chat.retry')"
          @click="emit('retry')"
        />
      </div>
    </template>
  </div>
</template>

<style scoped lang="sass">
.message
  display: flex
  flex-direction: column
  gap: 6px
  margin: 18px 0
  max-width: 100%

.message--user
  align-items: flex-end

.message__bubble
  max-width: 80%
  padding: 10px 16px
  border-radius: 18px
  line-height: 1.55
  background: rgba(127, 127, 127, 0.18)

// Never delivered: the text stays readable, the frame says it went no further.
.message__bubble--blocked
  background: rgba(245, 158, 11, 0.08)
  outline: 1px dashed rgba(245, 158, 11, 0.55)
  outline-offset: -1px

.message__text
  white-space: pre-wrap
  overflow-wrap: anywhere

.message__note
  display: inline-flex
  align-items: center
  gap: 6px
  font-size: 16px

// Dark-theme colours (default); light overrides live in styles/app.sass because
// scoped :global() drops the descendant selector. Both reach WCAG AA (>= 4.5:1).
.message__note--warning
  color: #fbbf24

.message__note--negative
  color: #f87171

.message__typing
  display: inline-flex
  gap: 4px
  padding: 8px 0
  span
    width: 6px
    height: 6px
    border-radius: 50%
    background: currentColor
    opacity: 0.4
    animation: pulse 1.2s infinite ease-in-out
    &:nth-child(2)
      animation-delay: 0.2s
    &:nth-child(3)
      animation-delay: 0.4s

@media (prefers-reduced-motion: reduce)
  .message__typing span
    animation: none

@keyframes pulse
  0%, 80%, 100%
    opacity: 0.4
  40%
    opacity: 1
</style>
