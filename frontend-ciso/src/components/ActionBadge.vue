<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import type { AuditAction } from '@/api/audit';

// Tinted pill; colours per action and theme live in styles/app.sass.
defineProps<{ action: AuditAction }>();
const { t } = useI18n();
</script>

<template>
  <span class="action-badge" :class="`action-badge--${action}`">{{ t(`actions.${action}`) }}</span>
</template>
