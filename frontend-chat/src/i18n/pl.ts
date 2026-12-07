// All user-facing copy. Keys are English; values are Polish.
export const pl = {
  app: {
    name: 'PromptGuard',
  },
  login: {
    title: 'Zaloguj się',
    email: 'E-mail',
    password: 'Hasło',
    submit: 'Zaloguj',
    required: 'To pole jest wymagane.',
    invalidCredentials: 'Nieprawidłowy e-mail lub hasło.',
    sessionExpired: 'Sesja wygasła, zaloguj się ponownie.',
    genericError: 'Nie udało się połączyć z serwerem.',
  },
  drawer: {
    newChat: 'Nowy czat',
    conversations: 'Rozmowy',
    empty: 'Brak rozmów',
    untitled: 'Nowa rozmowa',
    delete: 'Usuń',
    more: 'Więcej',
    logout: 'Wyloguj',
    toggleTheme: 'Przełącz motyw',
    toggleDrawer: 'Pokaż lub ukryj panel',
  },
  chat: {
    greeting: 'W czym mogę pomóc?',
    protected: 'Wiadomości sprawdza PromptGuard, zanim trafią do modelu.',
    placeholder: 'Napisz wiadomość…',
    send: 'Wyślij',
    retry: 'Ponów',
    thinking: 'Odpowiadam…',
    charCount: '{count} / {max}',
    responseBlocked: 'Odpowiedź modelu została zablokowana przez PromptGuard.',
    promptBlocked: 'Wiadomość zablokowana przez politykę bezpieczeństwa.',
    providerUnavailable: 'Dostawca LLM jest niedostępny.',
    classifierUnavailable:
      'Kontrola bezpieczeństwa jest chwilowo niedostępna. Spróbuj ponownie za chwilę.',
    networkError: 'Nie udało się połączyć z serwerem.',
  },
};
