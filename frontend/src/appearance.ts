import { useLayoutEffect, useState } from 'react';

const storageKey = 'worthpath.appearance';
export const appearanceOptions = { light: '浅色', system: '跟随系统', dark: '深色' } as const;
type Appearance = keyof typeof appearanceOptions;

function savedAppearance(): Appearance {
  try {
    const saved = localStorage.getItem(storageKey);
    if (saved === 'system' || saved === 'dark') return saved;
  } catch {
    // Browser storage may be disabled.
  }
  return 'light';
}

export function useAppearance() {
  const [appearance, setAppearance] = useState(savedAppearance);
  useLayoutEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const update = () => {
      const dark = appearance === 'dark' || (appearance === 'system' && media.matches);
      document.documentElement.dataset.theme = dark ? 'dark' : 'light';
      const bar = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
      if (bar) bar.content = dark ? '#192133' : '#ffffff';
    };
    update();
    if (appearance !== 'system') return;
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, [appearance]);
  function choose(value: string) {
    if (value !== 'light' && value !== 'dark' && value !== 'system') return;
    setAppearance(value);
    try {
      localStorage.setItem(storageKey, value);
    } catch {
      // The selection still applies to the current page.
    }
  }
  return { appearance, choose };
}
