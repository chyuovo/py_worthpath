import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { createPortal } from 'react-dom';
import { pendingRequests, pendingWrites, subscribeRequests } from './request-loading';
import { t, useLocale } from './i18n';

export function FullScreenLoading() {
  useLocale();
  const dialog = useRef<HTMLDialogElement>(null);
  const pending = useSyncExternalStore(subscribeRequests, pendingRequests, () => 0) > 0;
  const writing = useSyncExternalStore(subscribeRequests, pendingWrites, () => 0) > 0;
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    if (!pending) {
      setVisible(false);
      return;
    }
    const timer = setTimeout(() => setVisible(true), 220);
    return () => clearTimeout(timer);
  }, [pending]);
  useEffect(() => {
    const element = dialog.current;
    if (!writing || !visible || !element) return;
    element.showModal();
    return () => element.close();
  }, [writing, visible]);
  if (!visible || !pending) return null;
  if (!writing) {
    return <div className="request-progress" role="progressbar" aria-label={t('正在加载…')} />;
  }
  return createPortal(
    <dialog
      ref={dialog}
      className="fullscreen-loading"
      aria-label={t('正在处理…')}
      onCancel={(event) => event.preventDefault()}
    >
      <div className="loading-card" role="status">
        <span className="loading-spinner" aria-hidden="true" />
        <span>{t('正在处理…')}</span>
      </div>
    </dialog>,
    document.body,
  );
}
