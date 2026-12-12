import { lazy, Suspense, type ComponentType } from 'react';
import { t } from './i18n';

// Keep infrequent screens out of the initial ledger bundle. A stale tab may
// refer to a removed file after deployment, so reload only on explicit request.
function LoadError() {
  return (
    <section className="panel reload-note" role="alert">
      {t('此页面加载失败，请刷新后重试。')}
      <button className="secondary" onClick={() => window.location.reload()}>
        {t('重新加载')}
      </button>
    </section>
  );
}

function deferred<Props extends object>(load: () => Promise<ComponentType<Props>>) {
  const Panel = lazy(async () => {
    try {
      return { default: await load() };
    } catch {
      return { default: LoadError };
    }
  });
  return function DeferredPanel(props: Props) {
    return (
      <Suspense
        fallback={
          <p role="status" className="muted">
            {t('正在加载…')}
          </p>
        }
      >
        <Panel {...props} />
      </Suspense>
    );
  };
}

export const AgentConnections = deferred(() =>
  import('./AgentConnections').then((m) => m.AgentConnections),
);
export const AgentAuthorization = deferred(() =>
  import('./AgentReview').then((m) => m.AgentAuthorization),
);
export const AgentDrafts = deferred(() => import('./AgentDrafts').then((m) => m.AgentDrafts));
export const AdminPanel = deferred(() => import('./AdminPanel').then((m) => m.AdminPanel));
export const FirstPassword = deferred(() => import('./AdminPanel').then((m) => m.FirstPassword));
export const MetalPanel = deferred(() => import('./MetalPanel').then((m) => m.MetalPanel));
export const IconLibrary = deferred(() => import('./IconLibrary').then((m) => m.IconLibrary));
