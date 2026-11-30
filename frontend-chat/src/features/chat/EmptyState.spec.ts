import { describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import { appPlugins } from '@/test/plugins';
import EmptyState from './EmptyState.vue';

describe('EmptyState', () => {
  it('greets the user and says that messages pass through PromptGuard', () => {
    const wrapper = mount(EmptyState, {
      slots: { default: '<div data-test="input" />' },
      global: { plugins: appPlugins() },
    });

    expect(wrapper.get('h1').text()).toBe('W czym mogę pomóc?');
    expect(wrapper.get('[data-test="protected"]').text()).toBe(
      'Wiadomości sprawdza PromptGuard, zanim trafią do modelu.',
    );
    expect(wrapper.find('[data-test="input"]').exists()).toBe(true);
  });
});
