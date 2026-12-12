const pages = [
  'overview',
  'calendar',
  'account',
  'asset',
  'debt',
  'history',
  'settings',
  'schedules',
  'admin',
];
const sections = [
  'general',
  'display',
  'privacy',
  'security',
  'agent',
  'icons',
  'rates',
  'backup',
  'clear',
];
export function savedDefaultPage() {
  try {
    const value = localStorage.getItem('worthpath.defaultPage');
    return value && pages.includes(value) ? value : 'overview';
  } catch {
    return 'overview';
  }
}
export function saveDefaultPage(page: string) {
  if (!pages.includes(page)) return;
  try {
    localStorage.setItem('worthpath.defaultPage', page);
  } catch {
    /* Preference remains available for this session. */
  }
}
export function initialPage() {
  if (new URLSearchParams(location.search).has('agent_authorization')) return 'agent-review';
  const page = location.hash.slice(1).split('/')[0];
  return pages.includes(page) ? page : savedDefaultPage();
}
export function initialSettingsSection() {
  const [page, section] = location.hash.slice(1).split('/');
  return page === 'settings' && sections.includes(section) ? section : '';
}
export function persistPage(page: string, section: string, push = false, selected: string | null = null) {
  if (!pages.includes(page)) return;
  const hash =
    '#' + page + (page === 'settings' && sections.includes(section) ? '/' + section : '');
  if (location.hash === hash && (history.state?.positionId ?? null) === selected) return;
  const url = location.pathname + location.search + hash;
  const state = selected ? { positionId: selected } : null;
  if (push) history.pushState(state, '', url);
  else history.replaceState(state, '', url);
}

export function selectedFromHistory(page: string): string | null {
  const id = history.state?.positionId;
  return ['account', 'debt', 'asset'].includes(page) &&
    typeof id === 'string' && /^[0-9a-f-]{36}$/i.test(id) ? id : null;
}
