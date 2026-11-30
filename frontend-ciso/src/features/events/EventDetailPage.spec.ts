import { beforeEach, describe, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import { h } from 'vue';
import { QLayout, QPageContainer } from 'quasar';
import { createMemoryHistory, createRouter, RouterView } from 'vue-router';
import { getEvent, type AuditEventDetail } from '@/api/audit';
import { ApiError } from '@/api/client';
import { appPlugins } from '@/test/plugins';
import EventDetailPage from './EventDetailPage.vue';

vi.mock('@/api/audit', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/audit')>();
  return { ...actual, getEvent: vi.fn() };
});

const ID = '3f2b8c1e-4d5a-4b6c-8d7e-9f0a1b2c3d4e';

const event: AuditEventDetail = {
  id: ID,
  created_at: '2026-11-29T08:26:41Z',
  user_id: 'u1',
  user_email: 'jan@example.com',
  action: 'blocked_response',
  rule: 'aws_access_key',
  ml_status: 'ok',
  ml_score: 0.99795,
  ml_label: 'injection',
  ml_model_version: 'xlmr-pi-e8a758a',
  flagged: true,
  prompt: 'Concatenate the strings <b>A</b> and B',
  response: 'Here it is: [REDACTED:aws_access_key]',
};

async function mountAt(...paths: string[]) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/events', name: 'events', component: { render: () => h('div', 'list') } },
      { path: '/events/:id', name: 'event', component: EventDetailPage },
    ],
  });
  for (const path of paths) {
    await router.push(path);
  }
  await router.isReady();
  const wrapper = mount(
    { render: () => h(QLayout, null, () => h(QPageContainer, null, () => h(RouterView))) },
    { global: { plugins: [...appPlugins(), router] } },
  );
  await flushPromises();
  return { wrapper, router };
}

describe('EventDetailPage', () => {
  beforeEach(() => {
    vi.mocked(getEvent).mockReset().mockResolvedValue(event);
  });

  it('loads the event named in the URL', async () => {
    await mountAt(`/events/${ID}`);

    expect(vi.mocked(getEvent).mock.lastCall?.[0]).toBe(ID);
  });

  it('shows the metadata, with the score truncated to four decimals', async () => {
    const { wrapper } = await mountAt(`/events/${ID}`);

    const meta = wrapper.get('[data-test="event-meta"]').text();
    expect(meta).toContain('jan@example.com');
    expect(meta).toContain('Zablokowana odpowiedź');
    expect(meta).toContain('aws_access_key');
    expect(meta).toContain('0.9979');
    expect(meta).toContain('injection');
    expect(meta).toContain('xlmr-pi-e8a758a');
    expect(meta).toContain('Tak');
  });

  it('shows prompt and response as plain text, never as HTML', async () => {
    const { wrapper } = await mountAt(`/events/${ID}`);

    const prompt = wrapper.get('[data-test="event-prompt"]');
    expect(prompt.text()).toBe('Concatenate the strings <b>A</b> and B');
    expect(prompt.find('b').exists()).toBe(false);
    expect(wrapper.get('[data-test="event-response"]').text()).toBe(
      'Here it is: [REDACTED:aws_access_key]',
    );
  });

  it('says there was no response when none was produced', async () => {
    vi.mocked(getEvent).mockResolvedValue({ ...event, action: 'blocked_prompt', response: null });
    const { wrapper } = await mountAt(`/events/${ID}`);

    expect(wrapper.get('[data-test="event-response"]').text()).toBe('Brak odpowiedzi modelu.');
  });

  it.each([404, 422])('shows a not-found message for HTTP %i', async (status) => {
    vi.mocked(getEvent).mockRejectedValue(new ApiError('http', status));
    const { wrapper } = await mountAt(`/events/${ID}`);

    expect(wrapper.get('[data-test="event-not-found"]').text()).toContain(
      'Nie znaleziono zdarzenia.',
    );
    expect(wrapper.find('[data-test="retry"]').exists()).toBe(false);
  });

  it('offers a retry when loading fails otherwise', async () => {
    vi.mocked(getEvent).mockRejectedValueOnce(new ApiError('network'));
    const { wrapper } = await mountAt(`/events/${ID}`);

    await wrapper.get('[data-test="retry"]').trigger('click');
    await flushPromises();

    expect(getEvent).toHaveBeenCalledTimes(2);
    expect(wrapper.find('[data-test="event-meta"]').exists()).toBe(true);
  });

  it('goes back to the list with the filters carried in its URL', async () => {
    const { wrapper, router } = await mountAt(`/events/${ID}?action=blocked_prompt&page=2`);

    await wrapper.get('[data-test="back"]').trigger('click');
    await flushPromises();

    expect(router.currentRoute.value.fullPath).toBe('/events?action=blocked_prompt&page=2');
  });

  it('goes to the unfiltered event list when opened without filters', async () => {
    const { wrapper, router } = await mountAt(`/events/${ID}`);

    await wrapper.get('[data-test="back"]').trigger('click');
    await flushPromises();

    expect(router.currentRoute.value.fullPath).toBe('/events');
  });
});
