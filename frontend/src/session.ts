import type { User } from './api';

type Deadlines = Pick<User, 'sessionExpiresAt' | 'idleMinutes' | 'revealed' | 'revealUntil'>;
export type Expiration = 'session' | 'idle' | 'reveal';

export function expired(user: Deadlines, lastActivity: number, now: number): Expiration | null {
  if (user.sessionExpiresAt && Date.parse(user.sessionExpiresAt) <= now) return 'session';
  if (user.idleMinutes && lastActivity && now - lastActivity >= user.idleMinutes * 60_000)
    return 'idle';
  if (user.revealed && user.revealUntil && Date.parse(user.revealUntil) <= now) return 'reveal';
  return null;
}

// Background tabs can miss timers. Check the old deadline before accepting any
// new activity, including the first pointer event when a tab is resumed.
export function watchSession(
  user: Deadlines,
  lastActivity: { current: number },
  expire: (reason: Expiration) => void,
  notify: () => Promise<void>,
) {
  let lastSent = 0;
  let pending = false;
  let stopped = false;
  const check = () => {
    if (stopped) return true;
    const reason = expired(user, lastActivity.current, Date.now());
    if (!reason) return false;
    stopped = true;
    expire(reason);
    return true;
  };
  const activity = () => {
    if (document.hidden || check()) return;
    const now = Date.now();
    lastActivity.current = now;
    if (now - lastSent <= 15_000 || pending) return;
    pending = true;
    lastSent = now;
    void notify().finally(() => {
      pending = false;
    });
  };
  const timer = window.setInterval(check, 1000);
  const events = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart'];
  events.forEach((event) => window.addEventListener(event, activity, { passive: true }));
  document.addEventListener('visibilitychange', check);
  window.addEventListener('focus', check);
  window.addEventListener('pageshow', check);
  check();
  return () => {
    stopped = true;
    window.clearInterval(timer);
    events.forEach((event) => window.removeEventListener(event, activity));
    document.removeEventListener('visibilitychange', check);
    window.removeEventListener('focus', check);
    window.removeEventListener('pageshow', check);
  };
}
