import { useEffect, useRef, type ReactNode } from 'react';
import { X } from 'lucide-react';
import { t as tr } from './i18n';

export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-modal="true"
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
      className="veil native-modal"
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <section className="modal">
        <header>
          <h2 className={title.includes(tr('清空本账号数据')) ? 'danger-text' : undefined}>
            {title}
          </h2>
          <button className="icon" aria-label={tr('关闭')} onClick={close}>
            <X size={20} />
          </button>
        </header>
        {children}
      </section>
    </dialog>
  );
}
