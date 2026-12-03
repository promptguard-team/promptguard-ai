import { describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import { appPlugins } from '@/test/plugins';
import ConversationDrawer from './ConversationDrawer.vue';

function mountDrawer(userEmail = 'anna@example.com') {
  return mount(ConversationDrawer, {
    props: { conversations: [], activeId: null, userEmail, dark: true },
    global: { plugins: appPlugins() },
  });
}

describe('ConversationDrawer', () => {
  it('opens with the product brand above the new-chat button', () => {
    const wrapper = mountDrawer();

    const brand = wrapper.get('[data-test="drawer-brand"]');
    expect(brand.text()).toBe('PromptGuard');
    expect(brand.find('img').exists()).toBe(true);
  });

  it('shows the signed-in account with its initial and email', () => {
    const wrapper = mountDrawer('anna@example.com');

    const account = wrapper.get('[data-test="drawer-account"]');
    expect(account.get('[data-test="account-initial"]').text()).toBe('A');
    expect(account.text()).toContain('anna@example.com');
  });

  it('emits logout and theme toggles from the account bar', async () => {
    const wrapper = mountDrawer();

    const buttons = wrapper.get('[data-test="drawer-account"]').findAll('button');
    await buttons[0]!.trigger('click');
    await buttons[1]!.trigger('click');

    expect(wrapper.emitted('toggleTheme')).toHaveLength(1);
    expect(wrapper.emitted('logout')).toHaveLength(1);
  });
});
