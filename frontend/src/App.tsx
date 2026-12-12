import {
  initialPage,
  selectedFromHistory,
  savedDefaultPage,
  saveDefaultPage,
  persistPage,
  initialSettingsSection,
} from './page-preferences';
import { useAppearance, appearanceOptions } from './appearance';
import { PositionIcon } from './PositionIcon';
import { OptionalNote } from './LedgerFields';
import { PullToRefresh } from './PullToRefresh';
import { PrimaryNav } from './PrimaryNav';
import { t as tr, useLocale, LanguagePicker } from './i18n';
import {
  useState,
  useEffect,
  useRef,
  createElement,
  Fragment,
  type FormEvent,
  type ReactNode,
} from 'react';
import {
  LayoutDashboard,
  CalendarDays,
  Wallet,
  History as HistoryIcon,
  Settings,
  Plus,
  LogOut,
  ArrowLeft,
  Download,
  Upload,
  RefreshCw,
  Search,
  PenLine,
  TrendingUp,
  ArrowRightLeft,
  CircleAlert,
  ShieldCheck,
  Eye,
  EyeOff,
  ChevronRight,
  SlidersHorizontal,
  Palette,
  LockKeyhole,
  UserRound,
  Bot,
  Image,
  Trash2,
} from 'lucide-react';
import {
  api,
  ApiError,
  uncertainResult,
  currencies,
  money,
  positionAmount,
  accountInputAmount,
  iconUrl,
  today,
  nowMinute,
  displayTime,
  type User,
  type Position,
  type Overview,
  type History,
  type Rate,
  type PageResult,
  type Transfer,
} from './api';
import './style.css';
import './layout.css';
import './auth.css';
import './dashboard.css';
import { Brand } from './Brand';
import { AuthScreen } from './AuthScreen';
import {
  accountPages,
  settingsPages,
  navigationGroup,
  pageForUser,
  availablePages,
  navigationDestination,
} from './navigation';
import { watchSession } from './session';
import { Dashboard } from './Dashboard';
import { getDashboard, getTrend } from './dashboard-data';
import { Empty } from './Empty';
import { PositionSummary } from './PositionSummary';
import { categories, classification, excluded } from './positions';
import { HistoryTable } from './HistoryTable';
import { HistoryFilters } from './HistoryFilters';
import { allHistory, historyParams, recentRange, matchesPosition } from './ledger-filters';
import { allOverviewCards, overviewCardLabels } from './overview-cards';
import { useToast } from './Toast';
import { GroupOrderContext } from './GroupOrderContext';
import { GroupOrderList } from './GroupOrderList';
import { orderedGroups, mergeGroupOrder } from './group-order';
import { Calendar } from './Calendar';
import { Modal } from './Modal';
import { SchedulePanel, type Plan } from './SchedulePanel';
import {
  AgentConnections,
  AgentAuthorization,
  AgentDrafts,
  AdminPanel,
  FirstPassword,
  MetalPanel,
  IconLibrary,
} from './DeferredPanels';
import { savedLogin, rememberLogin } from './login-preferences';
import { PositionDeletion, deletionLabel } from './PositionDeletion';
import { IconPicker } from './IconPicker';
import { QuickTransfer } from './QuickTransfer';
import {
  QuickJournal,
  QuickRepayment,
  isPaidForMonth,
  isBookedToday,
  quickAccountVisible,
  canQuickRepay,
  type QuickEntry,
} from './QuickJournal';
import './ledger.css';
import { MovementForm, type MovementStart } from './MovementForm';
import { SubmissionRecovery } from './SubmissionRecovery';
import { MovementEditor, MovementHistory } from './MovementHistory';
import type { DebtOperation, MovementInput, PendingSubmission } from './movement';

async function createEntry(path: string, data: object) {
  const result = await api<{ id: string }>(path, 'POST', data);
  if (!result.id || typeof result.id !== 'string') throw new ApiError('服务响应异常', 502);
  return { ...result, hidden: 'hidden' in data && data.hidden === true };
}
const newItemLabel: Record<string, string> = {
  account: '新增账户',
  asset: '新增独立资产',
  debt: '新增债务',
};
const labels: Record<string, string> = {
  overview: '资产总览',
  account: '账户',
  asset: '独立资产',
  debt: '债务',
  history: '变化记录',
  calendar: '收支日历',
  schedules: '定时计划',
  settings: '设置与备份',
  admin: '管理员后台',
};
function Currency({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)}>
      {currencies.map((c) => (
        <option key={c}>{c}</option>
      ))}
    </select>
  );
}
function SwitchState() {
  return (
    <span className="switch-state" aria-hidden="true">
      <span>{tr('已显示')}</span>
      <span>{tr('已隐藏')}</span>
    </span>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className={label === tr('备注') ? 'field note-field' : 'field'}>
      <span>{tr(label)}</span>
      {children}
    </label>
  );
}
export default function App() {
  const [desktopNavigation, setDesktopNavigation] = useState(
    () => matchMedia('(min-width: 701px)').matches,
  );
  useEffect(() => {
    const query = matchMedia('(min-width: 701px)');
    const update = () => setDesktopNavigation(query.matches);
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);
  const locale = useLocale();
  const { appearance, choose } = useAppearance();
  useEffect(() => {
    const root = document.documentElement;
    const pointer = () => {
      root.dataset.input = 'pointer';
    };
    const keyboard = () => {
      root.dataset.input = 'keyboard';
    };
    document.addEventListener('pointerdown', pointer, true);
    document.addEventListener('keydown', keyboard, true);
    return () => {
      document.removeEventListener('pointerdown', pointer, true);
      document.removeEventListener('keydown', keyboard, true);
      delete root.dataset.input;
    };
  }, []);

  const sessionGeneration = useRef(0),
    loadGeneration = useRef(0);
  const authCheck = useRef<Promise<User> | null>(null);
  const [user, setUser] = useState<User | null>(null),
    [boot, setBoot] = useState(true),
    [page, setPage] = useState(initialPage),
    [positions, setPositions] = useState<Position[]>([]),
    [overview, setOverview] = useState<Overview | null>(null),
    [plans, setPlans] = useState<Plan[] | null>(null),
    [rates, setRates] = useState<Rate[]>([]),
    [selected, setSelected] = useState<string | null>(null),
    [modal, setModal] = useState<{
      kind: string;
      p?: Position;
      h?: History;
      transfer?: Transfer;
      operation?: DebtOperation;
      resume?: MovementStart;
      pending?: PendingSubmission;
      quick?: boolean;
      groups?: string[];
    } | null>(null),
    [busy, setBusy] = useState(false),
    [loading, setLoading] = useState(false),
    [error, setError] = useState(''),
    [success, setSuccess] = useState('');
  const actionLock = useRef<symbol | null>(null);
  const [calendarRefresh, setCalendarRefresh] = useState(0);
  const [newCategory, setNewCategory] = useState(categories.asset[0][0]);
  useEffect(() => {
    setNewCategory(categories[modal?.kind || 'asset']?.[0]?.[0] ?? '');
  }, [modal?.kind]);
  const [quickTransfer, setQuickTransfer] = useState<{
    sourceId?: string;
    targetId?: string;
  } | null>(null);
  const [quickEntries, setQuickEntries] = useState<QuickEntry[]>([]);
  const [quickMarkMode, setQuickMarkMode] = useState(false);
  const [hideBooked, setHideBooked] = useState(false);
  const [unpaidOnly, setUnpaidOnly] = useState(false);
  const [assetQuickMode, setAssetQuickMode] = useState(false);
  const [assetValueMode, setAssetValueMode] = useState(false);
  const [remember, setRemember] = useState(() => savedLogin().remember);
  const [registering, setRegistering] = useState(false);
  const [draftId, setDraftId] = useState(() =>
    new URLSearchParams(location.search).get('agent_operation'),
  );
  const [businessDay, setBusinessDay] = useState(today());
  const [repaymentMonth, setRepaymentMonth] = useState(today().slice(0, 7));
  const quickGeneration = useRef(0);
  useEffect(() => {
    const updateDay = () => {
      setBusinessDay(today());
      setRepaymentMonth(today().slice(0, 7));
    };
    const timer = setInterval(updateDay, 60000);
    window.addEventListener('focus', updateDay);
    return () => {
      clearInterval(timer);
      window.removeEventListener('focus', updateDay);
    };
  }, []);
  useEffect(() => {
    quickGeneration.current++;
    setQuickEntries([]);
    setQuickMarkMode(false);
    setHideBooked(false);
    setUnpaidOnly(false);
    setAssetQuickMode(false);
  }, [user?.username, user?.revealed]);
  const [showArchived, setShowArchived] = useState(false);
  const [search, setSearch] = useState('');
  const [readError, setReadError] = useState('');
  const [trendError, setTrendError] = useState('');
  const [recentError, setRecentError] = useState('');
  useEffect(() => {
    setShowArchived(false);
    setSearch('');
    setAccountGroup(null);
    setAssetQuickMode(false);
    setAssetValueMode(false);
    if (page !== 'account') {
      setQuickMode(false);
      setQuickMarkMode(false);
    }
  }, [page, user?.username]);
  const [quickMode, setQuickMode] = useState(false),
    [accountGroup, setAccountGroup] = useState<string | null>(null);
  useEffect(() => {
    setQuickTransfer(null);
  }, [page, quickMode, selected, user?.revealed]);
  useEffect(() => {
    setQuickTransfer((current) =>
      current &&
      [current.sourceId, current.targetId].some(
        (id) => id && !positions.some((p) => p.id === id && p.kind === 'account' && !p.archived),
      )
        ? null
        : current,
    );
  }, [positions]);
  function toggleQuickMode() {
    quickGeneration.current++;
    if (!quickMode) setQuickEntries([]);
    setQuickMode(!quickMode);
    setQuickMarkMode(false);
    setHideBooked(false);
    setUnpaidOnly(false);
    setQuickTransfer(null);
  }
  function rememberQuick(entry: QuickEntry, generation: number, session: number) {
    if (generation === quickGeneration.current && session === sessionGeneration.current)
      setQuickEntries((rows) => [entry, ...rows]);
  }
  async function saveQuickBalance(
    position: Position,
    data: Record<string, unknown>,
    track: boolean,
  ) {
    const generation = quickGeneration.current,
      session = sessionGeneration.current;
    const result = await createEntry('/positions/' + position.id + '/revisions', data);
    if (track)
      rememberQuick(
        {
          key: 'balance:' + result.id,
          kind: 'balance',
          id: result.id,
          positionId: position.id,
          title: position.name,
          currency: position.currency,
          before: positionAmount(position),
          after: positionAmount(position, String(data.amount)),
          date: String(data.date),
        },
        generation,
        session,
      );
    return result;
  }
  async function recordMovement(value: MovementInput, quick: boolean) {
    const generation = quickGeneration.current,
      session = sessionGeneration.current;
    const result = await createEntry('/transfers', value);
    if (!quick) return result;
    const label = tr(value.operation === 'repay' ? '还款' : '转账');
    if (generation === quickGeneration.current && session === sessionGeneration.current)
      setQuickTransfer(null);
    const source = positions.find((p) => p.id === value.sourceId),
      target = positions.find((p) => p.id === value.targetId);
    rememberQuick(
      {
        key: 'transfer:' + result.id,
        kind: 'transfer',
        id: result.id,
        positionId: value.sourceId,
        title: label + ' · ' + (source?.name || '') + ' → ' + (target?.name || ''),
        currency: source?.currency || '',
        amount: value.amount,
        received: value.received,
        fee: value.fee,
        targetCurrency: target?.currency,
        date: value.date,
      },
      generation,
      session,
    );
    return result;
  }
  async function markQuickRepayment(position: Position) {
    const month = today().slice(0, 7),
      previousMonth = position.lastRepaymentMonth ?? null;
    const nextMonth = isPaidForMonth(position, month) ? null : month;
    const generation = quickGeneration.current,
      session = sessionGeneration.current;
    const result = await api<{ updatedAt: string }>(
      '/positions/' + position.id + '/repayment-mark',
      'PATCH',
      { month: nextMonth, expectedMonth: previousMonth, expectedUpdatedAt: position.updatedAt },
    );
    rememberQuick(
      {
        key: 'mark:' + position.id + ':' + Date.now(),
        kind: 'mark',
        id: position.id,
        positionId: position.id,
        title: position.name,
        currency: position.currency,
        date: nowMinute(),
        previousMonth,
        month: nextMonth,
        markUpdatedAt: result.updatedAt,
      },
      generation,
      session,
    );
    return result;
  }
  async function toggleAssetInclusion(position: Position) {
    return api('/positions/' + position.id + '/inclusion', 'PATCH', {
      included: position.included === false,
      expectedIncluded: position.included !== false,
      expectedUpdatedAt: position.updatedAt,
    });
  }
  function undoQuick(entry: QuickEntry) {
    void act(async () => {
      if (entry.kind === 'balance')
        await api('/positions/' + entry.positionId + '/revisions/' + entry.id, 'DELETE');
      else if (entry.kind === 'transfer') await api('/transfers/' + entry.id, 'DELETE');
      else
        await api('/positions/' + entry.positionId + '/repayment-mark', 'PATCH', {
          month: entry.previousMonth ?? null,
          expectedMonth: entry.month ?? null,
          expectedUpdatedAt: entry.markUpdatedAt,
        });
      setQuickEntries((rows) =>
        rows.map((row) => (row.key === entry.key ? { ...row, undone: true } : row)),
      );
    }, tr('记录已撤回，相关余额已更新'));
  }
  function chooseQuickAccount(p: Position) {
    if (busy || loading) return;
    if (p.kind !== 'account' || p.archived) {
      setError(tr('请选择启用的账户'));
      return;
    }
    setQuickTransfer((current) => {
      if (!current) return current;
      if (!current.sourceId) return { sourceId: p.id };
      if (!current.targetId && p.id !== current.sourceId) return { ...current, targetId: p.id };
      return current;
    });
  }
  const [fxStatus, setFxStatus] = useState<{
    state: string;
    message: string;
    attemptedAt: string | null;
  } | null>(null);
  const [backup, setBackup] = useState<unknown>(null),
    [preview, setPreview] = useState<{
      positions: number;
      revisions: number;
      rates: number;
      message: string;
      baseCurrency: string;
      currentBaseCurrency: string;
    } | null>(null);
  const [clearStep, setClearStep] = useState(0),
    [clearConfirmation, setClearConfirmation] = useState(0);
  useToast(user ? error : '', 'error');
  useToast(success, 'success');
  useToast(fxStatus?.state === 'error' ? fxStatus.message : '', 'error');
  const [settingsSection, setSettingsSection] = useState(
      new URLSearchParams(location.search).has('agent_authorization') ||
        new URLSearchParams(location.search).has('agent_operation')
        ? 'agent'
        : initialSettingsSection(),
    ),
    [transfers, setTransfers] = useState<Transfer[]>([]);
  const [loadingMore, setLoadingMore] = useState(false);
  const [readingDetail, setReadingDetail] = useState(false);
  const [detailError, setDetailError] = useState('');
  const [historyRows, setHistoryRows] = useState<History[]>([]),
    [historyCursor, setHistoryCursor] = useState<string | null>(null),
    [transferCursor, setTransferCursor] = useState<string | null>(null);
  const [trendRange, setTrendRange] = useState(() => recentRange(today(), 90));
  const [historyFilter, setHistoryFilter] = useState(allHistory);
  const [historyKind, setHistoryKind] = useState<'history' | 'transfers'>('history');
  const previousPage = useRef('');
  const profileReady = useRef(false);
  const [dataVersion, setDataVersion] = useState(0);
  const previousDataVersion = useRef(0);
  const viewKey = [
    page,
    selected,
    page === 'settings' ? settingsSection : '',
    businessDay,
    page === 'overview' ? JSON.stringify(trendRange) : '',
    page === 'history' ? JSON.stringify([historyFilter, historyKind]) : '',
  ].join('|');
  const viewRef = useRef(viewKey);
  viewRef.current = viewKey;
  const userRef = useRef(user);
  userRef.current = user;
  const activityAt = useRef(0);
  function clearPrivateViews() {
    quickGeneration.current++;
    setQuickMode(false);
    setQuickEntries([]);
    setQuickTransfer(null);
    setReadingDetail(false);
    setDetailError('');
    setLinkOptions([]);
    setPlans(null);
    setCalendarRefresh(0);
    setHistoryFilter(allHistory);
    setSearch('');
    setAccountGroup(null);
    setPositions([]);
    setOverview(null);
    setHistoryRows([]);
    setHistoryCursor(null);
    setTransfers([]);
    setTransferCursor(null);
    setModal(null);
    setPreview(null);
    setBackup(null);
  }
  function hidePrivateViews() {
    loadGeneration.current++;
    clearPrivateViews();
    setUser((current) => current && { ...current, revealed: false, revealUntil: null });
  }
  async function lockHidden() {
    const session = sessionGeneration.current;
    await api('/auth/lock', 'POST');
    if (session === sessionGeneration.current) hidePrivateViews();
  }
  function clearAccount() {
    actionLock.current = null;
    setBusy(false);
    clearPrivateViews();
    setLoadingMore(false);
    setShowArchived(false);
    setUnpaidOnly(false);
    setHideBooked(false);
    setQuickMarkMode(false);
    setReadError('');
    setRecentError('');
    setTrendError('');
    setTrendRange(recentRange(today(), 90));
    setHistoryKind('history');
    setSettingsSection('');
    previousPage.current = '';
    profileReady.current = false;
    setClearStep(0);
    setClearConfirmation(0);
    activityAt.current = 0;
    sessionGeneration.current++;
    loadGeneration.current++;
    setUser(null);
    setRates([]);
    setFxStatus(null);
    setSelected(null);
    setPage('overview');
    setLoading(false);
    setSuccess('');
  }
  const report = (e: unknown) => {
    setError(e instanceof Error ? e.message : tr('操作失败'));
    if (e instanceof ApiError && e.status === 401) {
      clearAccount();
    }
  };
  async function load(refreshUser = false, rangeOnly = false, runDue = true, resync = true) {
    const session = sessionGeneration.current,
      request = ++loadGeneration.current,
      view = viewRef.current;
    const active = () =>
      session === sessionGeneration.current &&
      request === loadGeneration.current &&
      view === viewRef.current;
    setLoading(true);
    setLoadingMore(false);
    setReadError('');
    setDetailError('');
    setReadingDetail(false);
    const reloadVisibility = () => {
      if (resync) void load(true, false, false, false);
      else setReadError('显示范围已变化，请重新加载');
    };
    try {
      const settings =
        page === 'settings'
          ? await api<User & { rates: Rate[]; fxStatus: typeof fxStatus }>(
              '/settings' + (settingsSection === 'rates' ? '?rates=true' : ''),
            )
          : null;
      const s = settings ?? (refreshUser ? await api<User>('/auth/me') : userRef.current);
      if (!active() || !s) return;
      if (s.id && userRef.current?.id && s.id !== userRef.current.id) {
        clearAccount();
        setError(tr('登录账号已更改，请重新登录'));
        return;
      }
      if (s.mustChangePassword) {
        setUser(s);
        return;
      }
      const visibilityChanged = !!s.revealed !== !!userRef.current?.revealed;
      if (visibilityChanged) rangeOnly = false;
      if (refreshUser || settings) {
        setUser(s);
        if (visibilityChanged) clearPrivateViews();
        const allowed = pageForUser(page, s.hiddenMenus, s.role);
        if (allowed !== page) {
          setSelected(null);
          setPage(allowed);
          return;
        }
        if (s.role === 'readonly') {
          setQuickMode(false);
          setAssetQuickMode(false);
          setAssetValueMode(false);
          setModal((current) => (current?.kind === 'reveal' ? current : null));
        }
      }
      if (page === 'overview' && rangeOnly) {
        setTrendError('');
        const trend = await getTrend(trendRange);
        if (!active()) return;
        if (
          trend.revealed !== !!s.revealed ||
          trend.baseCurrency !== s.baseCurrency ||
          trend.baseCurrency !== overview?.baseCurrency
        )
          return reloadVisibility();
        setOverview((current) => current && { ...current, trend: trend.items });
      } else if (page === 'overview') {
        const result = await getDashboard(s, trendRange);
        if (!active()) return;
        if (!result) return reloadVisibility();
        setTrendError(result.trendError);
        setRecentError(result.recentError);
        setOverview(result.data);
      } else if (page === 'schedules') {
        const [accounts, schedules] = await Promise.all([
          api<Position[]>('/positions?kind=account'),
          api<Plan[]>('/schedules'),
        ]);
        if (!active()) return;
        setPositions(accounts);
        setPlans(schedules);
      } else if (['account', 'asset', 'debt'].includes(page)) {
        if (page === 'account' && !rangeOnly && runDue && s.role !== 'readonly') {
          try {
            const result = await api<{
              executed: number;
              errors: { message: string }[];
              hasMore: boolean;
            }>('/schedules/run', 'POST', {});
            if (!active()) return;
            if (result.errors.length) setError(result.errors[0].message);
            if (result.executed) setSuccess(tr('到期计划已记账') + ` (${result.executed})`);
          } catch (error) {
            if (!active()) return;
            if (error instanceof ApiError && error.status === 401) throw error;
            setError(tr('到期计划未能确认，请在定时计划中核对。'));
          }
        }
        const rows = await api<Position[]>('/positions?kind=' + page);
        if (!active()) return;
        const visible = s.revealed ? rows : rows.filter((row) => !row.hidden);
        setPositions(visible);
        if (selected) {
          if (visible.some((item) => item.id === selected))
            void readDetailHistory(selected, !!s.revealed, resync);
          else setSelected(null);
        }
      } else if (page === 'history') {
        const result = await api<PageResult<History | Transfer>>(
          '/' + historyKind + '?' + historyParams(historyFilter),
        );
        if (!active()) return;
        if (result.revealed !== !!s.revealed) return reloadVisibility();
        if (historyKind === 'history') {
          setHistoryRows(result.items as History[]);
          setHistoryCursor(result.nextCursor);
        } else {
          setTransfers(result.items as Transfer[]);
          setTransferCursor(result.nextCursor);
        }
      } else if (page === 'calendar') {
        setCalendarRefresh((value) => value + 1);
      } else if (settings) {
        setRates(settings.rates);
        setFxStatus(settings.fxStatus);
      }
    } catch (e) {
      if (!active()) return;
      if (e instanceof ApiError && e.status === 401) report(e);
      else if (selected && e instanceof ApiError && e.status === 404) {
        setSelected(null);
        report(e);
      } else {
        const message = e instanceof Error ? e.message : '操作失败';
        if (page === 'overview' && rangeOnly) setTrendError(message);
        else setReadError(message);
      }
    } finally {
      if (active()) setLoading(false);
    }
  }
  // The balance and actions remain available even if its history is slow or offline.
  async function readDetailHistory(id: string, revealed: boolean, resync = true) {
    const request = loadGeneration.current;
    const view = viewRef.current;
    const active = () => request === loadGeneration.current && view === viewRef.current;
    setReadingDetail(true);
    setDetailError('');
    setHistoryRows([]);
    setHistoryCursor(null);
    try {
      const data = await api<PageResult<History>>(
        '/positions/' + encodeURIComponent(id) + '/history?limit=50',
      );
      if (!active()) return;
      if (data.revealed !== revealed) {
        if (resync) void load(true, false, false, false);
        else setDetailError('显示范围已变化，请重新加载');
        return;
      }
      setHistoryRows(data.items);
      setHistoryCursor(data.nextCursor);
    } catch (e) {
      if (!active()) return;
      if (e instanceof ApiError && e.status === 401) report(e);
      else if (e instanceof ApiError && e.status === 404) {
        setSelected(null);
        report(e);
      } else setDetailError(e instanceof Error ? e.message : '操作失败');
    } finally {
      if (active()) setReadingDetail(false);
    }
  }
  async function more(kind: 'history' | 'transfers') {
    const session = sessionGeneration.current,
      view = viewRef.current,
      request = loadGeneration.current;
    const cursor = kind === 'history' ? historyCursor : transferCursor;
    if (!cursor || loading || loadingMore) return;
    setLoadingMore(true);
    try {
      const accountId = ['account', 'asset', 'debt'].includes(page) ? selected : null;
      const endpoint =
        kind === 'history' && accountId ? '/positions/' + accountId + '/history' : '/' + kind;
      const query = historyParams(accountId ? allHistory : historyFilter, cursor);
      const result = await api<PageResult<History | Transfer>>(endpoint + '?' + query);
      if (
        session !== sessionGeneration.current ||
        view !== viewRef.current ||
        request !== loadGeneration.current
      )
        return;
      if (result.revealed !== !!userRef.current?.revealed) {
        void load(true);
        return;
      }
      if (kind === 'history') {
        setHistoryRows((rows) => [...rows, ...(result.items as History[])]);
        setHistoryCursor(result.nextCursor);
      } else {
        setTransfers((rows) => [...rows, ...(result.items as Transfer[])]);
        setTransferCursor(result.nextCursor);
      }
    } catch (e) {
      if (session === sessionGeneration.current && view === viewRef.current) report(e);
    } finally {
      if (
        session === sessionGeneration.current &&
        view === viewRef.current &&
        request === loadGeneration.current
      )
        setLoadingMore(false);
    }
  }
  const [linkOptions, setLinkOptions] = useState<Position[]>([]);
  useEffect(() => {
    if (modal?.kind !== 'links') {
      setLinkOptions([]);
      return;
    }
    let cancelled = false;
    const session = sessionGeneration.current;
    void api<Position[]>('/positions')
      .then((rows) => {
        if (!cancelled && session === sessionGeneration.current)
          setLinkOptions(rows.filter((p) => p.kind !== 'debt'));
      })
      .catch((e) => {
        if (!cancelled && session === sessionGeneration.current) report(e);
      });
    return () => {
      cancelled = true;
    };
  }, [modal]);
  const [defaultPage, setDefaultPage] = useState(savedDefaultPage);
  useEffect(() => {
    const desktop = matchMedia('(min-width: 701px)');
    const restoreDesktopSection = () => {
      if (page !== 'settings') return;
      if (user?.role === 'readonly' && ['display', 'privacy', 'clear'].includes(settingsSection))
        setSettingsSection(desktop.matches ? 'general' : '');
      else if (desktop.matches && !settingsSection) setSettingsSection('general');
    };
    restoreDesktopSection();
    desktop.addEventListener('change', restoreDesktopSection);
    return () => desktop.removeEventListener('change', restoreDesktopSection);
  }, [page, settingsSection, user?.role]);
  useEffect(() => {
    const restore = () => {
      const current = userRef.current;
      if (!current || current.mustChangePassword) return;
      const next = pageForUser(initialPage(), current.hiddenMenus, current.role);
      setPage(next);
      setSettingsSection(next === 'settings' ? initialSettingsSection() : '');
      setSelected(selectedFromHistory(next));
      setModal(null);
    };
    window.addEventListener('popstate', restore);
    window.addEventListener('hashchange', restore);
    return () => {
      window.removeEventListener('popstate', restore);
      window.removeEventListener('hashchange', restore);
    };
  }, []);
  useEffect(() => {
    if (!user || user.mustChangePassword || page === 'agent-review') return;
    if (desktopNavigation && page === 'settings' && !settingsSection) return;
    persistPage(page, settingsSection, !!previousPage.current, selected);
    previousPage.current = page;
  }, [page, selected, settingsSection, !!user, user?.mustChangePassword, desktopNavigation]);
  const previousView = useRef('');
  const previousBusinessDay = useRef(businessDay);
  useEffect(() => {
    if (!user || user.mustChangePassword) return;
    const dayChanged = previousBusinessDay.current !== businessDay;
    previousBusinessDay.current = businessDay;
    const mutated = previousDataVersion.current !== dataVersion;
    previousDataVersion.current = dataVersion;
    const rangeOnly =
      !mutated &&
      !dayChanged &&
      page === 'overview' &&
      previousView.current.startsWith('overview|') &&
      !!overview;
    previousView.current = viewKey;
    if (!rangeOnly) setOverview(null);
    if (page !== 'calendar') setCalendarRefresh(0);
    if (page !== 'schedules') setPlans(null);
    setHistoryRows([]);
    setHistoryCursor(null);
    setTransfers([]);
    setTransferCursor(null);
    const needsProfile = !profileReady.current;
    profileReady.current = false;
    void load(needsProfile, rangeOnly, !mutated && !dayChanged && !selected);
    return () => {
      loadGeneration.current++;
    };
  }, [viewKey, !!user, user?.mustChangePassword, dataVersion]);
  useEffect(() => {
    const session = sessionGeneration.current;
    authCheck.current ||= api<User>('/auth/me');
    void authCheck.current
      .then((u) => {
        if (session !== sessionGeneration.current) return;
        profileReady.current = true;
        setUser(u);
        setPage((current) => pageForUser(current, u.hiddenMenus, u.role));
        if (u.lastActivity) activityAt.current = +new Date(u.lastActivity);
      })
      .catch((e) => {
        if (session === sessionGeneration.current && !(e instanceof ApiError && e.status === 401))
          report(e);
      })
      .finally(() => setBoot(false));
  }, []);
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [page, selected]);
  useEffect(() => {
    if (!user) return;
    const session = sessionGeneration.current;
    return watchSession(
      user,
      activityAt,
      (reason) => {
        if (session !== sessionGeneration.current) return;
        if (reason !== 'reveal') {
          clearAccount();
          setError(
            tr(reason === 'idle' ? '长时间无操作，已自动退出登录' : '登录已过期，请重新登录'),
          );
          if (reason === 'idle') void api('/auth/logout', 'POST').catch(() => {});
          return;
        }
        // Expiration can happen on a different page from the one that unlocked
        // the session. Invalidate old responses and let the current view reload.
        sessionGeneration.current++;
        hidePrivateViews();
        actionLock.current = null;
        setBusy(false);
        setDataVersion((version) => version + 1);
        setSuccess(tr('隐藏项目已锁定'));
      },
      async () => {
        try {
          await api('/auth/activity', 'POST');
        } catch (e) {
          if (session === sessionGeneration.current) report(e);
        }
      },
    );
  }, [!!user, user?.idleMinutes, user?.sessionExpiresAt, user?.revealed, user?.revealUntil]);
  function submitMovement(input: MovementInput, quick = false) {
    const message =
      input.operation === 'transfer'
        ? '转账已保存，双方余额已更新'
        : input.operation === 'repay'
          ? '还款已保存，双方余额已更新'
          : '账户与债务已同步更新';
    void act(() => recordMovement(input, quick), tr(message), { kind: 'movement', input, quick });
  }
  async function act(work: () => Promise<unknown>, message: string, recovery?: PendingSubmission) {
    if (busy || actionLock.current) return;
    const session = sessionGeneration.current;
    const lock = Symbol();
    actionLock.current = lock;
    setBusy(true);
    setError('');
    setSuccess('');
    try {
      const result = await work();
      if (session !== sessionGeneration.current) return;
      setSuccess(
        result &&
          typeof result === 'object' &&
          'message' in result &&
          typeof result.message === 'string'
          ? result.message
          : message,
      );
      const createdKind =
        modal && ['account', 'asset', 'debt'].includes(modal.kind) ? modal.kind : null;
      setModal(null);
      if (
        createdKind &&
        result &&
        typeof result === 'object' &&
        'id' in result &&
        typeof result.id === 'string'
      ) {
        if (modal?.resume) setModal(modal.resume);
        else if (page !== 'schedules') {
          resetFilters();
          setPage(createdKind);
          setSelected('hidden' in result && result.hidden && !user?.revealed ? null : result.id);
        }
      }
      setDataVersion((value) => value + 1);
    } catch (e) {
      if (session !== sessionGeneration.current) return;
      if (recovery && uncertainResult(e)) {
        setQuickTransfer(null);
        setModal({ kind: 'unconfirmed', pending: recovery });
      } else report(e);
    } finally {
      if (actionLock.current === lock) {
        actionLock.current = null;
        setBusy(false);
      }
    }
  }
  async function auth(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    if (registering && f.get('password') !== f.get('confirmation')) {
      setError(tr('两次输入的新密码不一致'));
      return;
    }
    const password = String(f.get('password'));
    if (
      registering &&
      (Array.from(password).length < 10 || new TextEncoder().encode(password).length > 72)
    ) {
      setError(tr('密码至少 10 个字符，最多 72 字节。'));
      return;
    }
    const session = ++sessionGeneration.current;
    setBusy(true);
    setError('');
    try {
      const signedIn = await api<User>(registering ? '/auth/register' : '/auth/login', 'POST', {
        username: String(f.get('username')).trim(),
        password: f.get('password'),
      });
      if (session !== sessionGeneration.current) return;
      const u = signedIn.mustChangePassword ? signedIn : await api<User>('/auth/me');
      if (session !== sessionGeneration.current) return;
      profileReady.current = !u.mustChangePassword;
      setRegistering(false);
      void rememberLogin(u.username, String(f.get('password')), remember);
      const agentReturn = new URLSearchParams(location.search).has('agent_authorization');
      setPage(
        agentReturn
          ? 'agent-review'
          : pageForUser(registering ? 'overview' : savedDefaultPage(), u.hiddenMenus, u.role),
      );
      if (agentReturn) setSettingsSection('agent');
      setSelected(null);
      setModal(null);
      activityAt.current = Date.now();
      setUser(u);
    } catch (e) {
      if (registering && uncertainResult(e)) {
        setRegistering(false);
        setError(tr('注册结果暂未确认，请先用刚设置的密码登录。'));
      } else report(e);
    } finally {
      setBusy(false);
    }
  }
  async function logout() {
    if (busy) return;
    setBusy(true);
    try {
      await api('/auth/logout', 'POST');
      clearAccount();
      setError('');
      setSuccess('');
    } catch (e) {
      report(e);
    } finally {
      setBusy(false);
    }
  }
  const p = positions.find((p) => p.id === selected && p.kind === page),
    canWrite = user?.role !== 'readonly',
    newAction = canWrite && (
      <button
        className="primary"
        onClick={() => setModal({ kind: page === 'overview' ? 'account' : page })}
      >
        <Plus size={17} />
        {tr(newItemLabel[page] || '新增账户')}
      </button>
    );
  if (boot)
    return (
      <div className="splash" role="status">
        {tr('正在加载…')}
      </div>
    );
  if (!user)
    return (
      <AuthScreen
        registering={registering}
        remember={remember}
        setRemember={setRemember}
        busy={busy}
        error={error}
        submit={auth}
        toggleMode={() => {
          setRegistering(!registering);
          setError('');
        }}
      />
    );
  if (user.mustChangePassword)
    return <FirstPassword changed={setUser} logout={() => void logout()} report={report} />;
  async function correctHistory(h: History) {
    if (h.reason.startsWith('transfer_') || h.reason.startsWith('loan_')) {
      const session = sessionGeneration.current,
        view = viewRef.current;
      try {
        const transfer = await api<Transfer>('/transfers/revision/' + h.id);
        if (session === sessionGeneration.current && view === viewRef.current)
          setModal({ kind: 'transfer-edit', transfer });
      } catch (e) {
        if (session === sessionGeneration.current && view === viewRef.current) report(e);
      }
      return;
    }
    const session = sessionGeneration.current,
      view = viewRef.current;
    try {
      const p = await api<Position>('/positions/' + h.positionId);
      if (session !== sessionGeneration.current || view !== viewRef.current) return;
      setModal({ kind: 'correction', p, h });
    } catch (e) {
      if (session === sessionGeneration.current && view === viewRef.current) report(e);
    }
  }
  function deleteHistory(h: History) {
    setError('');
    setModal({ kind: 'delete-record', h });
  }
  async function downloadBackup(forClear = false) {
    const session = sessionGeneration.current;
    setBusy(true);
    setError('');
    setSuccess('');
    try {
      const response = await fetch('/api/backup', { credentials: 'same-origin' });
      if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        throw new ApiError(result.message || tr('备份下载失败'), response.status);
      }
      if (!response.headers.get('content-type')?.includes('application/zip'))
        throw new Error(tr('备份文件格式错误'));
      const blob = await response.blob();
      if (!blob.size) throw new Error(tr('备份文件为空'));
      if (session !== sessionGeneration.current) return;
      const url = URL.createObjectURL(blob),
        a = document.createElement('a');
      a.href = url;
      a.download = 'worthpath-' + today() + '.zip';
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      setSuccess(tr('备份已生成，请确认文件已保存'));
      if (forClear) setClearStep(1);
    } catch (e) {
      if (session === sessionGeneration.current) report(e);
    } finally {
      if (session === sessionGeneration.current) setBusy(false);
    }
  }
  const agentParams = new URLSearchParams(location.search);
  if (agentParams.has('agent_authorization') || location.pathname === '/agent/authorize') {
    return (
      <main className="agent-review-page">
        <header className="agent-review-header">
          <a href="/">
            <Brand />
          </a>
          <span>{user.username}</span>
          <button className="text" disabled={busy} onClick={() => void logout()}>
            {tr('退出登录')}
          </button>
        </header>
        <AgentAuthorization id={agentParams.get('agent_authorization')} />
      </main>
    );
  }
  const nav = [
    ['overview', LayoutDashboard, '总览'],
    ['account', Wallet, '账户'],
    ['history', HistoryIcon, '记录'],
    ['calendar', CalendarDays, '日历'],
    ['settings', Settings, '设置'],
    ...(desktopNavigation ? [['admin', ShieldCheck, '管理员后台'] as const] : []),
  ] as const;
  const hiddenMenus = user.hiddenMenus || [];
  const settingsItems = [
    { key: 'general', label: '常规设置', Icon: SlidersHorizontal },
    { key: 'display', label: '显示与菜单', Icon: Palette },
    { key: 'privacy', label: '登录与隐私', Icon: LockKeyhole },
    { key: 'security', label: '账号与密码', Icon: UserRound },
    { key: 'agent', label: '连接 Agent', Icon: Bot },
    { key: 'icons', label: '图标库', Icon: Image },
    { key: 'rates', label: '每日汇率', Icon: TrendingUp },
    { key: 'backup', label: '备份与恢复', Icon: Download },
    { key: 'clear', label: '清空本账号数据', Icon: Trash2 },
  ].filter((item) => canWrite || !['display', 'privacy', 'clear'].includes(item.key));
  const hiddenAssetsButton = (
    <button
      className="secondary hidden-assets-action"
      aria-label={user.revealed ? tr('锁定隐藏资产') : tr('显示隐藏资产')}
      disabled={busy}
      onClick={() =>
        user.revealed
          ? void act(lockHidden, tr('隐藏资产已锁定'))
          : user.requireHiddenPassword === false
            ? void act(() => api('/auth/reveal', 'POST', {}), tr('隐藏资产已显示'))
            : setModal({ kind: 'reveal' })
      }
    >
      {user.revealed ? (
        <EyeOff size={17} aria-hidden="true" />
      ) : (
        <Eye size={17} aria-hidden="true" />
      )}
      <span className="hidden-assets-label">
        {' '}
        {user.revealed
          ? tr('锁定隐藏资产')
          : user.requireHiddenPassword === false
            ? tr('显示隐藏资产')
            : tr('显示隐藏资产（验证密码）')}
      </span>
    </button>
  );
  const activeGroup =
    page === 'admin' && !desktopNavigation
      ? 'settings'
      : page === 'history'
        ? 'history'
        : navigationGroup(page);
  const visibleNav = nav.filter(([key]) =>
    key === 'overview'
      ? !hiddenMenus.includes('overview')
      : !!navigationDestination(key, hiddenMenus, user.role),
  );
  const sectionPages =
    activeGroup === 'account'
      ? accountPages
      : activeGroup === 'settings'
        ? desktopNavigation
          ? settingsPages
          : [...settingsPages, 'admin']
        : [];
  function navigateTo(next: string, id?: string) {
    const allowed = pageForUser(next, hiddenMenus, user?.role);
    if (allowed === 'settings') setSettingsSection(desktopNavigation ? 'general' : '');
    if (allowed === page && !id && !selected) {
      window.scrollTo({ top: 0 });
      return;
    }
    setModal(null);
    setPage(allowed);
    setSelected(allowed === next && id ? id : null);
    if (allowed !== page) setPositions([]);
  }
  function checkSubmission(pending: PendingSubmission) {
    setModal(null);
    setDataVersion((n) => n + 1);
    if (pending.kind === 'create') {
      resetFilters();
      navigateTo(pending.page);
      return;
    }
    if (hiddenMenus.includes('history')) return;
    const movement = pending.kind === 'movement';
    const day = movement ? pending.input.date.slice(0, 10) : pending.day;
    setHistoryFilter({
      positionId: movement ? pending.input.sourceId : pending.positionId,
      from: day,
      to: day,
    });
    setHistoryKind(movement ? 'transfers' : 'history');
    navigateTo('history');
  }
  function resetFilters() {
    setSearch('');
    setAccountGroup(null);
    setUnpaidOnly(false);
    setHideBooked(false);
  }
  function startQuickEntry() {
    navigateTo('account');
    resetFilters();
    if (!quickMode) toggleQuickMode();
  }
  const groups = orderedGroups(
    positions.filter((p) => p.kind === 'account').map((p) => p.groupName || ''),
    user.accountGroupOrder,
  );
  const groupRanks = new Map(groups.map((g, index) => [g, index]));
  const visiblePositions = positions.filter(
    (p) =>
      p.kind === page &&
      matchesPosition(p, search) &&
      (showArchived || !p.archived) &&
      (page !== 'account' || accountGroup === null || (p.groupName || '') === accountGroup) &&
      (page !== 'account' ||
        !quickMode ||
        quickAccountVisible(p, repaymentMonth, businessDay, unpaidOnly, hideBooked)),
  );
  return createElement(
    GroupOrderContext.Provider,
    { value: user.accountGroupOrder || [] },
    <div className={user.showNotes === false ? 'app notes-hidden' : 'app'}>
      {
        <aside className="sidebar">
          <Brand />
          <p className="nav-caption">{tr('我的资产空间')}</p>
          <PrimaryNav
            active={activeGroup}
            label={tr('主导航')}
            items={visibleNav.map(([key, Icon, label]) => ({
              key,
              label: tr(
                desktopNavigation ? (key === 'account' ? '账户与资产' : labels[key]) : label,
              ),
              icon: <Icon size={19} />,
              select: () => navigateTo(navigationDestination(key, hiddenMenus, user.role)!),
            }))}
          />
          <div className="side-bottom">
            <div className="avatar">{user.username.slice(0, 1).toUpperCase()}</div>
            <div>
              <strong>{user.username}</strong>
              <small>
                {tr('个人账户 ·')}
                {user.baseCurrency}
              </small>
            </div>
            <button
              className="icon"
              aria-label={tr('退出登录')}
              disabled={busy}
              onClick={() => void logout()}
            >
              <LogOut size={18} />
            </button>
          </div>
        </aside>
      }
      <main>
        <header className="topbar">
          <span className="topbar-context">
            <span className="mobile-brand">
              <Brand />
            </span>
            <span className="topbar-date">
              <CalendarDays size={15} /> {businessDay}
            </span>
          </span>
          <div>
            <span className="currency-pill">
              {tr('本位币')} {user.baseCurrency}
            </span>
            {hiddenAssetsButton}
            <button
              className="icon mobile-logout"
              aria-label={tr('退出登录')}
              disabled={busy}
              onClick={() => void logout()}
            >
              <LogOut size={17} />
            </button>
            <button
              className="icon"
              aria-label={tr('刷新数据')}
              disabled={loading}
              onClick={() => void load(true)}
            >
              <RefreshCw className={loading ? 'refresh-spinning' : ''} size={17} />
            </button>
          </div>
        </header>
        <div
          className={
            page === 'account' && quickMode && !selected ? 'content quick-content' : 'content'
          }
        >
          {availablePages(sectionPages, hiddenMenus, user.role).length > 1 && (
            <nav className="section-nav" aria-label={tr('页面分类')}>
              {availablePages(sectionPages, hiddenMenus, user.role).map((key) => (
                <button
                  key={key}
                  type="button"
                  aria-current={page === key ? 'page' : undefined}
                  onClick={() => navigateTo(key)}
                >
                  {tr(labels[key])}
                </button>
              ))}
            </nav>
          )}
          {user.revealed && (
            <div role="status" className="reveal-banner">
              <ShieldCheck size={16} />
              {tr('当前包含隐藏资产 · 5 分钟后自动锁定')}
            </div>
          )}
          {selected && (
            <button className="text back" onClick={() => setSelected(null)}>
              <ArrowLeft size={16} /> {tr('返回列表')}
            </button>
          )}
          <div className="page-heading">
            <div>
              <h1>
                {p?.iconId && (
                  <img className="detail-icon" src={iconUrl(p.iconId)} alt={tr('账户图标')} />
                )}
                {p ? p.name : tr(labels[page])}
              </h1>
              {page === 'overview' && !user.revealed && (
                <p className="muted">{tr('隐藏项目未纳入')}</p>
              )}
            </div>
            <div className="actions">
              {canWrite &&
                page === 'overview' &&
                !hiddenMenus.includes('account') &&
                overview?.items.some((item) => item.kind === 'account') && (
                  <>
                    <button className="secondary" onClick={() => setModal({ kind: 'transfer' })}>
                      <ArrowRightLeft size={16} />
                      {tr('转账')}
                    </button>
                    <button className="primary" onClick={startQuickEntry}>
                      <PenLine size={16} />
                      {tr('记余额')}
                    </button>
                  </>
                )}
              {canWrite && page === 'account' && !selected && !quickMode && (
                <button className="secondary" onClick={() => setModal({ kind: 'transfer' })}>
                  <ArrowRightLeft size={16} />
                  {tr('转账')}
                </button>
              )}
              {(['account', 'asset', 'debt'].includes(page) ||
                (page === 'overview' &&
                  !!overview?.items.length &&
                  !hiddenMenus.includes('account') &&
                  !overview.items.some((item) => item.kind === 'account'))) &&
                !selected &&
                !(page === 'account' && quickMode) &&
                newAction}
            </div>
          </div>
          {user.role === 'readonly' && (
            <p className="muted" role="status">
              {tr('当前为只读账号，无法修改业务数据。')}
            </p>
          )}
          {page === 'overview' && <PullToRefresh refreshing={loading} refresh={() => load()} />}
          {readError && (
            <section className="panel reload-note" role="alert">
              <CircleAlert size={18} />
              <span>{tr(readError)}</span>
              <button className="secondary" onClick={() => void load(true, false, false)}>
                {tr('重新加载')}
              </button>
            </section>
          )}
          {loading &&
            !overview &&
            (!positions.length || page === 'history' || (page === 'schedules' && !plans)) &&
            !['calendar', 'settings', 'admin'].includes(page) && (
              <div className="loading-surface" role="status">
                {tr('正在加载…')}
              </div>
            )}
          {page === 'overview' && overview && (
            <Dashboard
              data={overview}
              user={user}
              range={trendRange}
              setRange={setTrendRange}
              open={navigateTo}
              create={(kind) => setModal({ kind })}
              settings={(section) => {
                navigateTo('settings');
                setSettingsSection(section);
              }}
              trendError={trendError}
              retryTrend={() => void load(true, true, false)}
              recentError={recentError}
              retryRecent={() => void load(true, false, false)}
            />
          )}
          {['account', 'asset', 'debt'].includes(page) &&
            !readError &&
            (!loading || positions.some((row) => row.kind === page)) &&
            (!selected || p) &&
            (p ? (
              <>
                <PositionSummary
                  key={p.id}
                  position={p}
                  user={user}
                  busy={busy}
                  onAction={(kind) => setModal({ kind, p })}
                  archive={() =>
                    void act(
                      () =>
                        api('/positions/' + p.id, 'PATCH', {
                          name: p.name,
                          category: p.category,
                          archived: !p.archived,
                        }),
                      tr(p.archived ? '项目已恢复' : '项目已归档'),
                    )
                  }
                />
                {p.kind === 'asset' && p.category === 'gold' && (
                  <MetalPanel readOnly={!canWrite} position={p} refresh={() => load(false, true)} />
                )}
                {p.kind === 'debt' && (
                  <section className="panel">
                    <div className="panel-title">
                      <h2>{tr('关联资产与账户')}</h2>
                      {canWrite && (
                        <button className="text" onClick={() => setModal({ kind: 'links', p })}>
                          {tr('管理关联')}
                        </button>
                      )}
                    </div>
                    <p className="muted">{tr('只展示关系，不改变资产或债务的统计。')}</p>
                    {p.outgoing.length ? (
                      p.outgoing.map((l) => (
                        <button
                          className="secondary"
                          key={l.targetId}
                          onClick={() => {
                            navigateTo(l.target.kind, l.targetId);
                          }}
                        >
                          {l.target.name}
                        </button>
                      ))
                    ) : (
                      <p>{tr('尚未关联')}</p>
                    )}
                  </section>
                )}
                <section className="panel">
                  <h2>{tr('余额与估值历史')}</h2>
                  <p className="muted">
                    {tr(
                      '每次更新保留独立历史，同日按记录顺序展示。错误记录可单独更正，后续变化自动重算。',
                    )}
                  </p>
                  {loading || readingDetail ? (
                    <p role="status">{tr('正在加载…')}</p>
                  ) : detailError ? (
                    <div className="reload-note" role="alert">
                      <span>{tr(detailError)}</span>
                      <button
                        className="secondary"
                        onClick={() => void readDetailHistory(p.id, !!user.revealed)}
                      >
                        {tr('重试')}
                      </button>
                    </div>
                  ) : (
                    <HistoryTable
                      rows={historyRows}
                      correct={!canWrite || p.archived ? undefined : (h) => void correctHistory(h)}
                      remove={!canWrite || p.archived ? undefined : deleteHistory}
                      busy={busy}
                    />
                  )}
                  {!loading && !readingDetail && historyCursor && (
                    <button
                      className="secondary more-history"
                      disabled={loading || loadingMore}
                      onClick={() => void more('history')}
                    >
                      {tr('加载更早记录')}
                    </button>
                  )}
                </section>
              </>
            ) : (
              <section
                className={page === 'account' && quickMode ? 'panel quick-account-panel' : 'panel'}
              >
                <div className="position-filters">
                  <label className="position-search">
                    <Search size={17} aria-hidden="true" />
                    <input
                      type="search"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder={tr('搜索名称、分组或币种')}
                      aria-label={tr('搜索名称、分组或币种')}
                    />
                  </label>
                  <button
                    type="button"
                    className={showArchived ? 'primary' : 'secondary'}
                    aria-pressed={showArchived}
                    onClick={() => setShowArchived((shown) => !shown)}
                  >
                    {showArchived ? (
                      <EyeOff size={17} aria-hidden="true" />
                    ) : (
                      <Eye size={17} aria-hidden="true" />
                    )}
                    {tr(showArchived ? '隐藏归档项目' : '显示归档项目')}
                  </button>
                </div>
                {page === 'account' && (
                  <>
                    <div
                      className={
                        'actions account-tools ' +
                        (quickMode ? 'account-tools-quick' : 'account-tools-browse')
                      }
                    >
                      {canWrite && (
                        <button
                          className={quickMode ? 'primary' : 'secondary'}
                          aria-pressed={quickMode}
                          disabled={busy}
                          onClick={toggleQuickMode}
                        >
                          {tr(quickMode ? '退出快速记账' : '快速记账')}
                        </button>
                      )}
                      {quickMode && (
                        <button
                          className={quickMarkMode ? 'primary' : 'secondary'}
                          disabled={busy}
                          aria-pressed={quickMarkMode}
                          onClick={() => {
                            setQuickMarkMode(!quickMarkMode);
                            setQuickTransfer(null);
                          }}
                        >
                          {tr(quickMarkMode ? '结束还款标记' : '标记本月还款')}
                        </button>
                      )}
                      {quickMode && (
                        <>
                          <button
                            type="button"
                            className="secondary"
                            disabled={
                              busy ||
                              positions.filter((p) => p.kind === 'account' && !p.archived).length <
                                2
                            }
                            onClick={() => {
                              setQuickMarkMode(false);
                              setHideBooked(false);
                              setUnpaidOnly(false);
                              setQuickTransfer({});
                            }}
                          >
                            {tr('转账')}
                          </button>
                          <button
                            className="secondary"
                            aria-pressed={unpaidOnly}
                            disabled={busy}
                            onClick={() => {
                              setUnpaidOnly(!unpaidOnly);
                              setQuickTransfer(null);
                            }}
                          >
                            {unpaidOnly ? (
                              <Eye size={17} aria-hidden="true" />
                            ) : (
                              <EyeOff size={17} aria-hidden="true" />
                            )}
                            {tr(unpaidOnly ? '显示全部账户' : '仅看本月未还款')}
                          </button>
                          <button
                            className="secondary"
                            aria-pressed={hideBooked}
                            disabled={busy}
                            onClick={() => {
                              setHideBooked(!hideBooked);
                              setQuickTransfer(null);
                            }}
                          >
                            {hideBooked ? (
                              <Eye size={17} aria-hidden="true" />
                            ) : (
                              <EyeOff size={17} aria-hidden="true" />
                            )}
                            {tr(hideBooked ? '显示当天有记录' : '隐藏当天有记录')}
                          </button>
                        </>
                      )}
                      <select
                        aria-label={tr('账户分组')}
                        value={accountGroup === null ? 'all' : JSON.stringify(accountGroup)}
                        onChange={(e) =>
                          setAccountGroup(
                            e.target.value === 'all' ? null : JSON.parse(e.target.value),
                          )
                        }
                      >
                        <option value="all">{tr('全部账户')}</option>
                        {groups.map((g) => (
                          <option key={g} value={JSON.stringify(g)}>
                            {g || tr('未分组')}
                          </option>
                        ))}
                      </select>
                      <button
                        className="secondary"
                        hidden={quickMode || !canWrite}
                        disabled={busy || groups.length < 2}
                        onClick={() => setModal({ kind: 'group-order', groups: [...groups] })}
                      >
                        {tr('分组排序')}
                      </button>
                    </div>
                    {quickMode && (
                      <p className="muted">
                        {tr(
                          quickMarkMode
                            ? '点击欠款账户卡片，标记或取消本月已还款。'
                            : quickTransfer !== null
                              ? '快速转账中：依次点击转出和转入账户卡片。'
                              : '点击账户卡片，直接填写当前余额。',
                        )}
                      </p>
                    )}
                  </>
                )}
                {page === 'asset' && canWrite && (
                  <>
                    <div className="actions account-tools">
                      <button
                        className={assetQuickMode ? 'primary' : 'secondary'}
                        disabled={busy}
                        aria-pressed={assetQuickMode}
                        onClick={() => {
                          setAssetQuickMode(!assetQuickMode);
                          setAssetValueMode(false);
                        }}
                      >
                        {tr(assetQuickMode ? '结束统计设置' : '快速设置计入总资产')}
                      </button>
                      <button
                        className={assetValueMode ? 'primary' : 'secondary'}
                        disabled={busy}
                        aria-pressed={assetValueMode}
                        onClick={() => {
                          setAssetValueMode(!assetValueMode);
                          setAssetQuickMode(false);
                        }}
                      >
                        {tr(assetValueMode ? '结束快速估值' : '快速设置估值')}
                      </button>
                    </div>
                    {assetValueMode && (
                      <p className="muted">
                        {tr('点击资产卡片填写最新估值；贵金属按报价自动估值。')}
                      </p>
                    )}
                    {assetQuickMode && (
                      <p className="muted">{tr('点击资产卡片，切换是否计入总资产。')}</p>
                    )}
                    {assetQuickMode && user.includeIndependentAssets === false && (
                      <p className="muted">
                        {tr('独立资产总开关已关闭；单项设置已保存，开启总开关后生效。')}
                      </p>
                    )}
                  </>
                )}
                {visiblePositions.length ? (
                  <div
                    className={
                      'position-grid' +
                      (page === 'account' && quickMode ? ' quick-dense-grid' : '') +
                      (quickTransfer !== null && page === 'account' ? ' quick-transfer-select' : '')
                    }
                  >
                    {visiblePositions
                      .sort((a, b) =>
                        page === 'account'
                          ? (groupRanks.get(a.groupName || '') || 0) -
                            (groupRanks.get(b.groupName || '') || 0)
                          : 0,
                      )
                      .map((p, index, rows) => (
                        <Fragment key={p.id}>
                          {page === 'account' &&
                            accountGroup === null &&
                            (index === 0 ||
                              (rows[index - 1].groupName || '') !== (p.groupName || '')) && (
                              <h3 className="account-group-title">{p.groupName || tr('未分组')}</h3>
                            )}
                          <button
                            className={
                              'position-card' +
                              (p.name.length > 40 ||
                              money(positionAmount(p), p.currency).length > 18
                                ? ' position-wide'
                                : '') +
                              (quickTransfer?.sourceId === p.id
                                ? ' quick-source'
                                : quickTransfer?.targetId === p.id
                                  ? ' quick-target'
                                  : '')
                            }
                            aria-pressed={
                              quickTransfer
                                ? quickTransfer.sourceId === p.id || quickTransfer.targetId === p.id
                                : undefined
                            }
                            disabled={
                              busy ||
                              (page === 'asset' &&
                                assetValueMode &&
                                (p.archived || p.category === 'gold')) ||
                              (!!quickTransfer && p.archived) ||
                              (page === 'account' &&
                                quickMode &&
                                quickMarkMode &&
                                (p.side !== 'liability' || p.archived))
                            }
                            key={p.id}
                            onClick={() =>
                              page === 'asset' && assetValueMode
                                ? setModal({ kind: 'revision', p })
                                : page === 'asset' && assetQuickMode
                                  ? void act(() => toggleAssetInclusion(p), tr('统计设置已保存'))
                                  : quickMode && quickMarkMode && page === 'account'
                                    ? p.kind === 'account' && p.side === 'liability' && !p.archived
                                      ? void act(() => markQuickRepayment(p), tr('还款标记已保存'))
                                      : undefined
                                    : quickTransfer !== null && page === 'account' && quickMode
                                      ? chooseQuickAccount(p)
                                      : page === 'account' && quickMode && !p.archived
                                        ? setModal({ kind: 'revision', p, quick: true })
                                        : setSelected(p.id)
                            }
                          >
                            <PositionIcon position={p} />
                            <div className="position-identity">
                              <h3>{p.name}</h3>
                              {isPaidForMonth(p, repaymentMonth) && (
                                <span className="badge repayment-paid">{tr('本月已还款')}</span>
                              )}
                              {quickMode && page === 'account' && isBookedToday(p, businessDay) && (
                                <span className="badge repayment-paid">{tr('当天有记账记录')}</span>
                              )}
                              {assetQuickMode && page === 'asset' && !excluded(p, user) && (
                                <span className="badge repayment-paid">{tr('计入总资产')}</span>
                              )}
                              {excluded(p, user) && (
                                <span className="badge">{tr('不计入总览')}</span>
                              )}
                              <p className="position-secondary">{classification(p)}</p>
                            </div>
                            <div className="position-amount">
                              <strong
                                className={positionAmount(p).startsWith('-') ? 'danger-text' : ''}
                              >
                                {p.valuationAvailable === false
                                  ? tr('待估值')
                                  : money(positionAmount(p), p.currency)}
                                {p.metalGrams && <small> · {p.metalGrams} g</small>}
                              </strong>
                              <small
                                className="position-secondary"
                                hidden={p.currency === user.baseCurrency}
                              >
                                {tr('折合')}{' '}
                                {p.converted === null
                                  ? tr(p.valuationAvailable === false ? '待估值' : '缺少汇率')
                                  : money(positionAmount(p, p.converted || '0'), user.baseCurrency)}
                              </small>
                            </div>
                          </button>
                        </Fragment>
                      ))}
                  </div>
                ) : positions.some((p) => p.kind === page) ? (
                  <p className="muted" role="status">
                    {tr('当前筛选下没有项目，可切换筛选查看其他项目。')}
                    <button
                      className="text"
                      onClick={() => {
                        resetFilters();
                        setShowArchived(true);
                      }}
                    >
                      {tr('清除筛选并显示全部')}
                    </button>
                  </p>
                ) : (
                  <Empty
                    title={tr('还没有') + tr(labels[page])}
                    body={tr('添加真实数据后，这里将展示原币余额和历史变化。')}
                    action={newAction}
                  />
                )}
              </section>
            ))}
          {page === 'account' && quickMode && !selected && (
            <aside className="quick-session-panel panel" aria-label={tr('快速记账操作')}>
              {quickTransfer !== null && (
                <section className="quick-transfer-card">
                  <div className="panel-title">
                    <h2>{tr('快速转账')}</h2>
                    <button
                      type="button"
                      className="icon"
                      aria-label={tr('关闭快速转账')}
                      disabled={busy}
                      onClick={() => setQuickTransfer(null)}
                    >
                      ×
                    </button>
                  </div>
                  {!quickTransfer.sourceId ? (
                    <p>{tr('点击账户卡片选择转出账户')}</p>
                  ) : !quickTransfer.targetId ? (
                    <>
                      <p>
                        {tr('转出账户：')}
                        {positions.find((p) => p.id === quickTransfer.sourceId)?.name}
                      </p>
                      <p>{tr('点击另一张账户卡片选择转入账户')}</p>
                      <button type="button" className="text" onClick={() => setQuickTransfer({})}>
                        {tr('重新选择')}
                      </button>
                    </>
                  ) : (
                    positions.some((p) => p.id === quickTransfer.sourceId) &&
                    positions.some((p) => p.id === quickTransfer.targetId) && (
                      <QuickTransfer
                        key={quickTransfer.sourceId + quickTransfer.targetId}
                        source={positions.find((p) => p.id === quickTransfer.sourceId)!}
                        target={positions.find((p) => p.id === quickTransfer.targetId)!}
                        busy={busy}
                        changeSource={() => setQuickTransfer({})}
                        changeTarget={() => setQuickTransfer({ sourceId: quickTransfer.sourceId })}
                        submit={(data) => submitMovement(data, true)}
                      />
                    )
                  )}
                </section>
              )}
              <QuickJournal entries={quickEntries} busy={busy} undo={undoQuick} />
            </aside>
          )}
          {page === 'history' && (
            <>
              <section className="panel history-panel">
                <HistoryFilters
                  key={String(user.revealed)}
                  kind={historyKind}
                  setKind={setHistoryKind}
                  filter={historyFilter}
                  apply={setHistoryFilter}
                  report={report}
                />
                {!loading && !readError && historyKind === 'transfers' && (
                  <>
                    <MovementHistory
                      rows={transfers}
                      filtered={Object.values(historyFilter).some(Boolean)}
                      busy={busy}
                      hiddenMenus={hiddenMenus}
                      open={navigateTo}
                      edit={
                        canWrite
                          ? (transfer) => setModal({ kind: 'transfer-edit', transfer })
                          : undefined
                      }
                      remove={
                        canWrite
                          ? (transfer) => {
                              setError('');
                              setModal({ kind: 'delete-record', transfer });
                            }
                          : undefined
                      }
                    />
                    {transferCursor && (
                      <button
                        className="secondary more-history"
                        disabled={loading || loadingMore}
                        onClick={() => void more('transfers')}
                      >
                        {tr('加载更早转账')}
                      </button>
                    )}
                  </>
                )}
                {!loading && !readError && historyKind === 'history' && (
                  <>
                    <p className="muted">{tr('按发生时间倒序显示，金额保留原币。')}</p>
                    <HistoryTable
                      rows={historyRows}
                      filtered={Object.values(historyFilter).some(Boolean)}
                      correct={canWrite ? (h) => void correctHistory(h) : undefined}
                      remove={canWrite ? deleteHistory : undefined}
                      busy={busy}
                      hiddenMenus={hiddenMenus}
                      open={(h) => navigateTo(h.kind, h.positionId)}
                    />
                    {historyCursor && (
                      <button
                        className="secondary more-history"
                        disabled={loading || loadingMore}
                        onClick={() => void more('history')}
                      >
                        {tr('加载更早记录')}
                      </button>
                    )}
                  </>
                )}
              </section>
            </>
          )}
          {page === 'schedules' && plans && !readError && (
            <section className="panel">
              <SchedulePanel
                readOnly={!canWrite}
                accounts={positions}
                rows={plans}
                createAccount={
                  hiddenMenus.includes('account') ? undefined : () => setModal({ kind: 'account' })
                }
                report={report}
                refresh={() => setDataVersion((value) => value + 1)}
              />
            </section>
          )}
          {page === 'calendar' && (
            <Calendar
              syncProfile={() => void load(true, false, false)}
              revealed={!!user.revealed}
              baseCurrency={user.baseCurrency}
              refreshVersion={calendarRefresh}
              report={report}
            />
          )}
          {page === 'admin' && user.role === 'admin' && <AdminPanel user={user} report={report} />}
          {page === 'settings' && (
            <>
              <div className={'settings-layout' + (settingsSection ? ' settings-detail-open' : '')}>
                <nav className="settings-list" aria-label={tr('设置分类')}>
                  {settingsItems.map(({ key, label, Icon }) => (
                    <button
                      key={key}
                      aria-current={settingsSection === key ? 'page' : undefined}
                      onClick={() => setSettingsSection(key)}
                    >
                      <Icon className="settings-row-icon" size={20} aria-hidden="true" />
                      <span>{tr(label)}</span>
                      <ChevronRight size={18} aria-hidden="true" />
                    </button>
                  ))}
                  {!desktopNavigation &&
                    availablePages(['schedules', 'admin'], hiddenMenus, user.role).map((key) => (
                      <button key={key} onClick={() => navigateTo(key)}>
                        {key === 'admin' ? (
                          <UserRound className="settings-row-icon" size={20} aria-hidden="true" />
                        ) : (
                          <CalendarDays
                            className="settings-row-icon"
                            size={20}
                            aria-hidden="true"
                          />
                        )}
                        <span>{tr(labels[key])}</span>
                        <ChevronRight size={18} aria-hidden="true" />
                      </button>
                    ))}
                </nav>
                <div className="settings-detail">
                  <button className="text settings-back" onClick={() => setSettingsSection('')}>
                    <ArrowLeft size={17} />
                    {tr('返回设置列表')}
                  </button>
                  {!settingsSection && (
                    <p className="muted settings-placeholder">{tr('选择一项设置')}</p>
                  )}
                  {settingsSection === 'icons' && (
                    <section className="panel">
                      <IconLibrary readOnly={!canWrite} />
                    </section>
                  )}
                  {settingsSection === 'agent' && (
                    <AgentConnections
                      key={user.role}
                      readOnly={!canWrite}
                      changed={() => void load()}
                    />
                  )}
                  {settingsSection === 'security' && (
                    <section className="panel">
                      <h2>{tr('账号与密码')}</h2>
                      <p className="muted">{tr('修改后其他登录会话将退出，当前会话保持登录。')}</p>
                      <form
                        key={user.username}
                        onSubmit={(e) => {
                          e.preventDefault();
                          const form = e.currentTarget,
                            f = new FormData(form);
                          const username = String(f.get('username')).trim(),
                            newPassword = String(f.get('newPassword'));
                          if (newPassword !== String(f.get('confirmPassword'))) {
                            setError(tr('两次输入的新密码不一致'));
                            return;
                          }
                          void act(async () => {
                            const result = await api('/auth/credentials', 'PATCH', {
                              currentPassword: f.get('currentPassword'),
                              ...(username !== user.username ? { username } : {}),
                              ...(newPassword ? { newPassword } : {}),
                            });
                            form.reset();
                            return result;
                          }, tr('账号与密码已更新'));
                        }}
                      >
                        <Field label={tr('账号')}>
                          <input
                            name="username"
                            autoComplete="username"
                            required
                            minLength={3}
                            maxLength={64}
                            defaultValue={user.username}
                          />
                        </Field>
                        <Field label={tr('当前密码')}>
                          <input
                            name="currentPassword"
                            type="password"
                            autoComplete="current-password"
                            required
                            minLength={10}
                            maxLength={72}
                          />
                        </Field>
                        <Field label={tr('新密码（不修改请留空）')}>
                          <input
                            name="newPassword"
                            type="password"
                            autoComplete="new-password"
                            minLength={10}
                            maxLength={72}
                          />
                        </Field>
                        <Field label={tr('确认新密码')}>
                          <input
                            name="confirmPassword"
                            type="password"
                            autoComplete="new-password"
                            minLength={10}
                            maxLength={72}
                          />
                        </Field>
                        <button className="primary" disabled={busy}>
                          {tr('保存修改')}
                        </button>
                      </form>
                    </section>
                  )}
                  <div className="settings-grid">
                    <section className="panel" hidden={settingsSection !== 'general'}>
                      <div className="panel-title">
                        <h2>{tr('常规设置')}</h2>
                        <button className="text" disabled={busy} onClick={() => void logout()}>
                          <LogOut size={16} />
                          {tr('退出登录')}
                        </button>
                      </div>
                      <p className="muted">
                        {tr('账号：')}
                        {user.username}
                        {tr('。切换本位币会重新换算整个历史，原币数据保留。')}
                      </p>
                      <div className="browser-preferences">
                        <LanguagePicker />
                        <label>
                          {tr('外观')}
                          <select
                            aria-label={tr('外观')}
                            value={appearance}
                            onChange={(event) => choose(event.target.value)}
                          >
                            {Object.entries(appearanceOptions).map(([key, name]) => (
                              <option key={key} value={key}>
                                {tr(name)}
                              </option>
                            ))}
                          </select>
                        </label>
                      </div>
                      <label className="default-page-picker">
                        {tr('默认打开的页面')}
                        <select
                          value={defaultPage}
                          onChange={(e) => {
                            setDefaultPage(e.target.value);
                            saveDefaultPage(e.target.value);
                          }}
                        >
                          {availablePages(
                            [
                              'overview',
                              'calendar',
                              'account',
                              'asset',
                              'debt',
                              'history',
                              'settings',
                              'schedules',
                              'admin',
                            ],
                            hiddenMenus,
                            user.role,
                          ).map((key) => (
                            <option key={key} value={key}>
                              {tr(labels[key])}
                            </option>
                          ))}
                        </select>
                        <small className="muted">
                          {tr('在此浏览器登录或打开新入口时使用；刷新保留当前页面。')}
                        </small>
                      </label>
                      {canWrite && (
                        <form
                          onSubmit={(e) => {
                            e.preventDefault();
                            const f = new FormData(e.currentTarget);
                            void act(
                              () =>
                                api('/settings', 'PATCH', { baseCurrency: f.get('baseCurrency') }),
                              tr('设置已保存'),
                            );
                          }}
                        >
                          <Field label={tr('本位币')}>
                            <select
                              name="baseCurrency"
                              defaultValue={user.baseCurrency}
                              key={user.baseCurrency}
                            >
                              {currencies.map((c) => (
                                <option key={c}>{c}</option>
                              ))}
                            </select>
                          </Field>
                          <button className="primary" disabled={busy}>
                            {tr('保存设置')}
                          </button>
                        </form>
                      )}
                    </section>
                    <section className="panel" hidden={!canWrite || settingsSection !== 'display'}>
                      <h2>{tr('显示与菜单')}</h2>
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          const f = new FormData(e.currentTarget);
                          void act(
                            () =>
                              api('/settings', 'PATCH', {
                                hiddenMenus: [
                                  'overview',
                                  'account',
                                  'asset',
                                  'debt',
                                  'history',
                                  'calendar',
                                  'schedules',
                                ].filter((key) => !f.has('menu_' + key)),
                                showNotes: f.has('showNotes'),
                                includeIndependentAssets: f.has('includeIndependentAssets'),
                                overviewCards: allOverviewCards.filter((key) =>
                                  f.has('card_' + key),
                                ),
                              }),
                            tr('设置已保存'),
                          );
                        }}
                      >
                        <label className="switch-row">
                          <span>{tr('独立资产计入总览')}</span>
                          <input
                            type="checkbox"
                            role="switch"
                            name="includeIndependentAssets"
                            defaultChecked={user.includeIndependentAssets !== false}
                            key={String(user.includeIndependentAssets)}
                          />
                        </label>
                        <p className="muted">
                          {tr('关闭后，独立资产不参与总额和净资产轨迹，资料与历史仍保留。')}
                        </p>
                        <h3>{tr('导航菜单')}</h3>
                        <p className="muted">
                          {tr(
                            '选择需要显示的菜单项。设置入口始终保留，隐藏仅影响导航，不删除数据。',
                          )}
                        </p>
                        <div className="menu-preferences">
                          {[
                            'overview',
                            'account',
                            'asset',
                            'debt',
                            'history',
                            'calendar',
                            'schedules',
                          ].map((key) => (
                            <label key={key} className="switch-row">
                              <span>{tr(labels[key])}</span>
                              <input
                                type="checkbox"
                                role="switch"
                                aria-label={tr(labels[key]) + tr('显示')}
                                name={'menu_' + key}
                                key={key + String(user.hiddenMenus)}
                                defaultChecked={!(user.hiddenMenus || []).includes(key)}
                              />
                              <SwitchState />
                            </label>
                          ))}
                        </div>
                        <label className="switch-row">
                          <span>{tr('显示备注')}</span>
                          <input
                            type="checkbox"
                            role="switch"
                            name="showNotes"
                            aria-label={tr('显示备注')}
                            key={String(user.showNotes)}
                            defaultChecked={user.showNotes !== false}
                          />
                          <SwitchState />
                        </label>
                        <p className="muted">
                          {tr('关闭后隐藏列表、详情及编辑表单中的备注，已有备注仍会保留在备份中。')}
                        </p>

                        <h3>{tr('总览显示卡片')}</h3>
                        <p className="muted">
                          {tr('选择资产总览需要显示的卡片，数据和记录仍会保留。')}
                        </p>
                        <div className="menu-preferences">
                          {allOverviewCards.map((key) => (
                            <label className="switch-row" key={key}>
                              <span>{tr(overviewCardLabels[key])}</span>
                              <input
                                name={'card_' + key}
                                type="checkbox"
                                role="switch"
                                aria-label={tr(overviewCardLabels[key]) + tr('显示')}
                                key={key + String(user.overviewCards)}
                                defaultChecked={(user.overviewCards ?? allOverviewCards).includes(
                                  key,
                                )}
                              />
                              <SwitchState />
                            </label>
                          ))}
                        </div>
                        <button className="primary" disabled={busy}>
                          {tr('保存设置')}
                        </button>
                      </form>
                    </section>
                    <section className="panel" hidden={!canWrite || settingsSection !== 'privacy'}>
                      <h2>{tr('登录与隐私')}</h2>
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          const f = new FormData(e.currentTarget);
                          void act(
                            () =>
                              api('/settings', 'PATCH', {
                                sessionHours: Number(f.get('sessionHours')),
                                idleMinutes: Number(f.get('idleMinutes')),
                                requireHiddenPassword: f.has('requireHiddenPassword'),
                              }),
                            tr('设置已保存'),
                          );
                        }}
                      >
                        <Field label={tr('登录有效期（小时）')}>
                          <input
                            name="sessionHours"
                            type="number"
                            min="1"
                            max="720"
                            step="1"
                            required
                            defaultValue={user.sessionHours ?? 168}
                            key={user.sessionHours}
                          />
                        </Field>
                        <p className="muted">
                          {tr(
                            '范围 1 小时至 30 天（720 小时）。保存后当前登录重新计时，其他会话沿用原到期时间；后续登录使用新设置。',
                          )}
                        </p>
                        {user.sessionExpiresAt && (
                          <p className="muted">
                            {tr('当前会话到期：')}
                            {new Date(user.sessionExpiresAt).toLocaleString(locale, {
                              timeZone: 'Asia/Hong_Kong',
                            })}
                          </p>
                        )}
                        <Field label={tr('无操作自动退出（分钟）')}>
                          <select
                            name="idleMinutes"
                            key={user.idleMinutes}
                            defaultValue={user.idleMinutes}
                          >
                            {[...new Set([0, 5, 15, 30, 60, 120, 1440, user.idleMinutes])]
                              .sort((a, b) => a - b)
                              .map((n) => (
                                <option key={n} value={n}>
                                  {n === 0 ? tr('关闭自动退出') : n + tr(' 分钟')}
                                </option>
                              ))}
                          </select>
                        </Field>
                        <p className="muted">
                          {tr(
                            '0 为关闭；最长 1440 分钟。到时退出登录并清除页面数据，浏览器标签页保留。',
                          )}
                        </p>

                        <label className="switch-row">
                          <span>{tr('查看隐藏资产需要密码')}</span>
                          <input
                            name="requireHiddenPassword"
                            type="checkbox"
                            role="switch"
                            aria-label={tr('查看隐藏资产需要密码')}
                            key={String(user.requireHiddenPassword)}
                            defaultChecked={user.requireHiddenPassword !== false}
                          />
                        </label>
                        <p className="muted">
                          {tr(
                            '关闭后，已登录账号可直接显示隐藏资产。每次显示持续 5 分钟，也可手动锁定；保存此设置会锁定所有会话的隐藏资产。',
                          )}
                        </p>
                        <button className="primary" disabled={busy}>
                          {tr('保存设置')}
                        </button>
                      </form>
                    </section>
                    <section className="panel" hidden={settingsSection !== 'rates'}>
                      <h2>{tr('每日汇率')}</h2>
                      {fxStatus && (
                        <p className="muted" role="status">
                          {tr(fxStatus.message)}
                          {fxStatus.attemptedAt
                            ? ' · ' +
                              new Date(fxStatus.attemptedAt).toLocaleString(locale, {
                                timeZone: 'Asia/Hong_Kong',
                              })
                            : ''}
                        </p>
                      )}
                      <p className="muted">
                        {tr(
                          '服务器每小时检查当日是否已尝试更新。外部请求固定下载公共汇率表，不发送个人数据。失败保留已有汇率，可稍后重试。',
                        )}
                      </p>
                      <button
                        hidden={!canWrite}
                        className="secondary"
                        disabled={busy}
                        onClick={() =>
                          void act(
                            () => api('/rates/refresh', 'POST'),
                            tr('汇率已更新至数据源最新可用日期'),
                          )
                        }
                      >
                        <RefreshCw size={16} />
                        {tr('立即更新')}
                      </button>
                      <p className="muted">
                        {tr('公共参考汇率可能与银行成交价不同；休市日日期可能滞后。')}
                      </p>
                    </section>
                  </div>
                  <section className="panel" hidden={settingsSection !== 'rates'}>
                    <h2>{tr('已保存汇率')}</h2>
                    {rates.length ? (
                      <div className="table-wrap">
                        <table>
                          <thead>
                            <tr>
                              <th>{tr('原币 → 本位币')}</th>
                              <th>{tr('汇率')}</th>
                              <th>{tr('日期')}</th>
                              <th>{tr('来源')}</th>
                            </tr>
                          </thead>
                          <tbody>
                            {rates.slice(0, 100).map((r) => (
                              <tr key={r.currency + r.baseCurrency + r.date}>
                                <td>
                                  {r.currency} → {r.baseCurrency}
                                </td>
                                <td>{r.rate}</td>
                                <td>{r.date.slice(0, 10)}</td>
                                <td>{r.source === 'manual' ? tr('历史导入') : 'Frankfurter'}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <Empty
                        title={tr('没有保存的外币汇率')}
                        body={tr('添加外币项目后更新并保存自动汇率。')}
                      />
                    )}
                  </section>
                  {settingsSection === 'rates' && (
                    <MetalPanel readOnly={!canWrite} refresh={() => load(false, true)} />
                  )}
                  <section className="panel" hidden={!canWrite || settingsSection !== 'clear'}>
                    <h2 className="danger-text">{tr('清空本账号数据')}</h2>
                    <p className="muted">
                      {tr(
                        '清除本账号全部账户、资产、债务、历史、私有图标和汇率（包括隐藏资产）；保留登录账号、个人设置和已发布的共享图标。请先下载备份并确认文件已保存。',
                      )}
                    </p>
                    {clearStep === 0 ? (
                      <button
                        className="secondary"
                        disabled={busy}
                        onClick={() => void downloadBackup(true)}
                      >
                        <Download size={16} />
                        {tr('第一步：下载备份')}
                      </button>
                    ) : clearStep === 1 ? (
                      <button
                        className="secondary"
                        disabled={busy}
                        onClick={async () => {
                          try {
                            const s = await api<{ ready: boolean }>('/backup/clear-status');
                            if (!s.ready) throw new Error(tr('备份尚未完成，请重新下载'));
                            setClearStep(2);
                          } catch (e) {
                            report(e);
                          }
                        }}
                      >
                        {tr('备份已保存，进入下一步')}
                      </button>
                    ) : (
                      <form
                        onSubmit={(e) => {
                          e.preventDefault();
                          if (new FormData(e.currentTarget).get('confirmation') === tr('确定清空'))
                            setClearConfirmation(1);
                        }}
                      >
                        <Field label={tr('输入“确定清空”以确认')}>
                          <input
                            name="confirmation"
                            required
                            pattern={tr('确定清空')}
                            autoComplete="off"
                          />
                        </Field>
                        <button className="danger" disabled={busy}>
                          {tr('清空本账号数据')}
                        </button>
                      </form>
                    )}
                    {clearStep > 0 && (
                      <button className="text" onClick={() => setClearStep(0)}>
                        {tr('取消清空 / 重新下载')}
                      </button>
                    )}
                  </section>
                  <section className="panel" hidden={settingsSection !== 'backup'}>
                    <h2>{tr('数据备份与恢复')}</h2>
                    <p className="muted">
                      {tr(
                        'ZIP 内分文件保存可读 JSON，包括全部账户、资产、债务、历史、关联、币种、设置、汇率、图标及配对转账，不限制记录条数；不包含任何认证凭据。备份含个人财务信息，请妥善保管。',
                      )}
                    </p>
                    <div className="actions">
                      <button
                        className="secondary"
                        disabled={busy}
                        onClick={() => void downloadBackup()}
                      >
                        <Download size={16} />
                        {tr('下载我的数据备份')}
                      </button>{' '}
                      {canWrite && (
                        <label className="secondary file-button">
                          <Upload size={16} />
                          {tr('选择备份并验证')}
                          <input
                            type="file"
                            accept=".zip,application/zip"
                            disabled={busy}
                            onChange={async (e) => {
                              setBackup(null);
                              setPreview(null);
                              setError('');
                              const file = e.target.files?.[0];
                              if (!file) return;
                              const uploadSession = sessionGeneration.current;
                              setBusy(true);
                              try {
                                if (file.size > 512 * 1024 * 1024)
                                  throw new Error(tr('ZIP 文件不能超过 512 MB（不限制记录条数）'));
                                const form = new FormData();
                                form.append('file', file);
                                const response = await fetch('/api/backup/upload', {
                                  method: 'POST',
                                  body: form,
                                  credentials: 'same-origin',
                                });
                                const result = await response.json();
                                if (!response.ok)
                                  throw new ApiError(
                                    result.message || tr('ZIP 验证失败'),
                                    response.status,
                                  );
                                if (uploadSession !== sessionGeneration.current) return;
                                setBackup(result.token);
                                setPreview(result);
                              } catch (err) {
                                if (uploadSession === sessionGeneration.current) report(err);
                              } finally {
                                setBusy(false);
                                e.target.value = '';
                              }
                            }}
                          />
                        </label>
                      )}
                    </div>
                    {canWrite && preview && (
                      <div className="import-preview">
                        <h3>{tr('导入预览')}</h3>
                        <p>
                          {preview.positions} {tr('个项目 ·')}
                          {preview.revisions} {tr('条历史 ·')}
                          {preview.rates} {tr('条汇率')}
                        </p>
                        <p>
                          {tr('备份本位币')}
                          {preview.baseCurrency} {tr('/ 当前本位币')}
                          {preview.currentBaseCurrency}
                        </p>
                        <p>{tr(preview.message)}</p>
                        <button
                          className="primary"
                          disabled={busy}
                          onClick={() =>
                            void act(async () => {
                              await api('/backup/import-file', 'POST', {
                                confirmed: true,
                                token: backup,
                              });
                              setPreview(null);
                              setBackup(null);
                            }, tr('备份已完整导入'))
                          }
                        >
                          {tr('确认追加导入')}
                        </button>
                        <button
                          className="text"
                          onClick={() => {
                            setPreview(null);
                            setBackup(null);
                          }}
                        >
                          {tr('取消')}
                        </button>
                      </div>
                    )}
                  </section>
                </div>
              </div>
            </>
          )}
        </div>
      </main>
      {clearConfirmation > 0 && (
        <Modal
          key={clearConfirmation}
          title={
            clearConfirmation === 1
              ? tr('第一次确认：清空本账号数据')
              : tr('第二次确认：清空本账号数据')
          }
          close={() => {
            if (!busy) setClearConfirmation(0);
          }}
        >
          <p className="danger-text">
            {clearConfirmation === 1
              ? tr('将清空本账号全部财务数据及私有图标，请确认备份已保存。')
              : tr('这是最后一次确认。清空后只能通过备份恢复，其他用户的数据不受影响。')}
          </p>
          <p className="muted">{tr('登录账号、个人设置和已发布的共享图标会保留。')}</p>
          <div className="modal-actions clear-confirm-actions">
            {clearConfirmation === 1 ? (
              <>
                <button
                  autoFocus
                  className="secondary"
                  disabled={busy}
                  onClick={() => setClearConfirmation(0)}
                >
                  {tr('取消清空')}
                </button>
                <button className="danger" disabled={busy} onClick={() => setClearConfirmation(2)}>
                  {tr('继续清空')}
                </button>
              </>
            ) : (
              <>
                <button
                  className="danger"
                  disabled={busy}
                  onClick={() =>
                    void act(async () => {
                      await api('/backup/clear', 'POST', { confirmation: tr('确定清空') });
                      setClearConfirmation(0);
                      setClearStep(0);
                      setSelected(null);
                      setBackup(null);
                      setPreview(null);
                    }, tr('本账号数据已清空'))
                  }
                >
                  {busy ? tr('正在清空…') : tr('最终确认清空')}
                </button>
                <button
                  autoFocus
                  className="secondary"
                  disabled={busy}
                  onClick={() => setClearConfirmation(0)}
                >
                  {tr('取消清空')}
                </button>
              </>
            )}
          </div>
        </Modal>
      )}
      {modal?.kind === 'group-order' && modal.groups && (
        <Modal title={tr('分组排序')} close={() => !busy && setModal(null)}>
          <GroupOrderList
            groups={modal.groups}
            busy={busy}
            onChange={(groups) =>
              setModal((current) =>
                current?.kind === 'group-order' ? { ...current, groups } : current,
              )
            }
          />
          <div className="modal-actions">
            <button className="secondary" disabled={busy} onClick={() => setModal(null)}>
              {tr('取消')}
            </button>
            <button
              className="primary"
              disabled={busy}
              onClick={() =>
                void act(
                  () =>
                    api('/settings', 'PATCH', {
                      accountGroupOrder: mergeGroupOrder(
                        modal.groups!,
                        user.accountGroupOrder || [],
                      ),
                    }),
                  tr('分组顺序已保存'),
                )
              }
            >
              {tr(busy ? '正在保存…' : '保存')}
            </button>
          </div>
        </Modal>
      )}
      {modal?.kind === 'delete-record' && (
        <Modal
          title={tr('删除记录')}
          close={() => {
            if (!busy) setModal(null);
          }}
        >
          <p>
            {modal.h
              ? modal.h.name
              : modal.transfer?.source.name + ' ↔ ' + modal.transfer?.target.name}
          </p>
          <p className="muted">
            {displayTime(modal.h ? modal.h.time || modal.h.date : modal.transfer!.date)}
          </p>
          <p>
            {tr(
              modal.transfer ||
                modal.h?.reason.startsWith('transfer_') ||
                modal.h?.reason.startsWith('loan_')
                ? '这笔资金往来的双方记录将一起删除，并重算后续余额。'
                : '这条记录将被删除，并重算后续余额。',
            )}
          </p>
          <p className="danger-text">{tr('删除后无法撤销，请确认已保存所需备份。')}</p>

          <div className="modal-actions clear-confirm-actions">
            <button className="secondary" autoFocus disabled={busy} onClick={() => setModal(null)}>
              {tr('取消')}
            </button>
            <button
              className="danger"
              disabled={busy}
              onClick={() =>
                void act(
                  () =>
                    api(
                      modal.h
                        ? '/positions/' + modal.h.positionId + '/revisions/' + modal.h.id
                        : '/transfers/' + modal.transfer!.id,
                      'DELETE',
                    ),
                  tr('记录已删除，余额和日历已更新'),
                )
              }
            >
              {busy ? tr('正在处理…') : tr('确认删除')}
            </button>
          </div>
        </Modal>
      )}
      {modal?.kind === 'transfer-edit' && modal.transfer && (
        <Modal
          title={tr('修改资金往来')}
          close={() => {
            if (!busy) setModal(null);
          }}
        >
          <MovementEditor
            row={modal.transfer}
            busy={busy}
            save={(id, data) =>
              void act(
                () => api('/transfers/' + id, 'PUT', data),
                tr('记录已修改，余额和日历已更新'),
              )
            }
          />
        </Modal>
      )}
      {modal && !['transfer-edit', 'delete-record', 'group-order'].includes(modal.kind) && (
        <Modal
          key={modal.kind}
          title={
            modal.pending
              ? tr('提交结果尚未确认')
              : modal.kind === 'debt-payment' || modal.kind === 'transfer'
                ? tr('资金往来')
                : modal.kind === 'quick-repayment'
                  ? tr('账户还款')
                  : modal.kind === 'delete-position'
                    ? tr('删除') + deletionLabel(modal.p!)
                    : modal.kind === 'reveal'
                      ? tr('验证密码以显示隐藏资产')
                      : modal.kind === 'edit'
                        ? tr('编辑项目')
                        : modal.kind === 'revision'
                          ? tr('更新余额 / 估值')
                          : modal.kind === 'correction'
                            ? tr('更正历史记录')
                            : modal.kind === 'links'
                              ? tr('管理债务关联')
                              : tr(newItemLabel[modal.kind] || labels[modal.kind])
          }
          close={() => {
            if (busy) return;
            setModal(modal.resume ?? null);
            if (modal.pending) setDataVersion((n) => n + 1);
          }}
        >
          {modal.kind === 'delete-position' && modal.p ? (
            <PositionDeletion
              position={modal.p}
              busy={busy}
              cancel={() => setModal(null)}
              remove={(confirmation) =>
                void act(
                  async () => {
                    await api('/positions/' + modal.p!.id, 'DELETE', { confirmation });
                    setSelected(null);
                  },
                  deletionLabel(modal.p!) + '已删除',
                )
              }
            />
          ) : modal.kind === 'quick-repayment' && modal.p ? (
            <QuickRepayment
              target={modal.p}
              accounts={positions}
              busy={busy}
              submit={(data) => submitMovement(data, true)}
              create={() =>
                setModal({
                  kind: 'account',
                  resume: { kind: 'debt-payment', p: modal.p, operation: 'repay' },
                })
              }
            />
          ) : modal.kind === 'transfer' || modal.kind === 'debt-payment' ? (
            <MovementForm
              start={{ kind: modal.kind, p: modal.p, operation: modal.operation }}
              hiddenMenus={hiddenMenus}
              busy={busy}
              report={report}
              create={(kind, resume) => setModal({ kind, resume })}
              submit={submitMovement}
            />
          ) : modal.pending ? (
            <SubmissionRecovery
              pending={modal.pending}
              busy={busy}
              canCheck={modal.pending.kind === 'create' || !hiddenMenus.includes('history')}
              check={() => checkSubmission(modal.pending!)}
              retry={submitMovement}
            />
          ) : (
            <form
              className="entry-form"
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget),
                  v = Object.fromEntries(f.entries()),
                  kind = modal.kind,
                  mp = modal.p;
                if (modal.quick) v.date = nowMinute();
                if (kind === 'reveal') {
                  void act(
                    () => api('/auth/reveal', 'POST', { password: f.get('password') }),
                    tr('隐藏资产已解锁 5 分钟'),
                  );
                } else if (kind === 'links') {
                  void act(
                    () =>
                      api('/positions/' + mp!.id + '/links', 'PUT', {
                        targetIds: f.getAll('targetIds'),
                      }),
                    tr('关联已更新'),
                  );
                } else if (kind === 'revision' || kind === 'correction') {
                  void act(
                    () =>
                      modal.h
                        ? api('/positions/' + mp!.id + '/revisions/' + modal.h.id, 'PUT', {
                            ...v,
                            amount: accountInputAmount(mp!, String(v.amount)),
                          })
                        : saveQuickBalance(
                            mp!,
                            { ...v, amount: accountInputAmount(mp!, String(v.amount)) },
                            !!modal.quick,
                          ),
                    tr('金额历史已保存，总览已重新计算'),
                    { kind: 'balance', positionId: mp!.id, day: String(v.date).slice(0, 10) },
                  );
                } else if (kind === 'edit') {
                  void act(
                    () =>
                      api('/positions/' + mp!.id, 'PATCH', {
                        ...v,
                        ...(f.has('iconId') ? { iconId: f.get('iconId') || null } : {}),
                        archived: mp!.archived,
                        hidden: f.get('hidden') === 'on',
                        included: f.get('included') === 'on',
                      }),
                    tr('项目资料已保存'),
                  );
                } else if (kind === 'asset' && v.category === 'gold') {
                  void act(
                    () =>
                      createEntry('/metals/holdings', {
                        name: v.name,
                        currency: v.currency,
                        notes: v.notes,
                        date: v.date,
                        metalType: v.metalType,
                        metalGrams: v.metalGrams,
                        metalCostPerGram: v.metalCostPerGram || null,
                        autoValuation: true,
                        hidden: f.has('hidden'),
                        included: f.has('included'),
                      }),
                    tr('项目已添加'),
                    { kind: 'create', page: kind },
                  );
                } else {
                  const category = String(v.category),
                    side =
                      kind === 'account' && ['credit_card', 'loan'].includes(category)
                        ? 'liability'
                        : kind === 'debt'
                          ? String(v.side)
                          : 'asset';
                  void act(
                    () =>
                      createEntry('/positions', {
                        ...v,
                        ...(f.has('iconId') ? { iconId: f.get('iconId') || null } : {}),
                        kind,
                        side,
                        amount: accountInputAmount({ kind, side }, String(v.amount)),
                        hidden: f.get('hidden') === 'on',
                        included: f.get('included') === 'on',
                      }),
                    tr('项目已添加'),
                    { kind: 'create', page: kind },
                  );
                }
              }}
            >
              <div className="form-body">
                {modal.kind === 'reveal' && (
                  <Field label={tr('登录密码')}>
                    <input
                      name="password"
                      type="password"
                      autoComplete="current-password"
                      required
                      maxLength={72}
                    />
                  </Field>
                )}
                {['account', 'asset', 'debt', 'edit'].includes(modal.kind) && (
                  <>
                    <Field label={tr('名称')}>
                      <input
                        name="name"
                        defaultValue={modal.p?.name}
                        required
                        maxLength={100}
                        autoFocus
                      />
                    </Field>
                    <Field label={tr('类别')}>
                      <select
                        name="category"
                        onChange={(e) => setNewCategory(e.target.value)}
                        defaultValue={modal.p?.category || categories[modal.kind]?.[0][0]}
                      >
                        {categories[modal.p?.kind || modal.kind].map(([v, label]) => (
                          <option key={v} value={v}>
                            {tr(label)}
                          </option>
                        ))}
                      </select>
                    </Field>
                    {modal.kind === 'account' && ['credit_card', 'loan'].includes(newCategory) && (
                      <p className="muted">
                        {tr('负数表示欠款，正数表示溢缴存款；溢缴部分计入总资产。')}
                      </p>
                    )}
                  </>
                )}
                {modal.kind === 'debt' && (
                  <>
                    <Field label={tr('债务方向')}>
                      <select name="side" defaultValue="liability">
                        <option value="liability">{tr('欠款（待还）')}</option>
                        <option value="asset">{tr('借款（待收）')}</option>
                      </select>
                    </Field>
                    <p className="muted">
                      {tr(
                        '已有债务填写剩余本金；新借入或借出可先填0，保存后通过账户联动操作记录资金。',
                      )}
                    </p>
                  </>
                )}
                {['account', 'asset', 'debt'].includes(modal.kind) && (
                  <Field label={tr('原币币种')}>
                    <select name="currency" defaultValue={user.baseCurrency}>
                      {currencies.map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                  </Field>
                )}
                {['account', 'asset', 'debt', 'revision', 'correction'].includes(modal.kind) &&
                  !(modal.kind === 'asset' && newCategory === 'gold') && (
                    <Field
                      label={
                        tr(
                          (modal.p?.kind ?? modal.kind) === 'debt'
                            ? '剩余本金'
                            : (modal.p?.kind ?? modal.kind) === 'asset'
                              ? '当前估值'
                              : '当前余额',
                        ) + (modal.p ? '（' + modal.p.currency + '）' : '')
                      }
                    >
                      <input
                        name="amount"
                        inputMode="decimal"
                        required
                        pattern={
                          modal.p?.kind === 'account' || modal.kind === 'account'
                            ? '-?(0|[1-9][0-9]{0,15})(\\.[0-9]{1,8})?'
                            : '(0|[1-9][0-9]{0,15})(\\.[0-9]{1,8})?'
                        }
                        defaultValue={
                          modal.p
                            ? accountInputAmount(modal.p, modal.h?.after || modal.p.amount)
                            : modal.kind === 'debt'
                              ? '0'
                              : ''
                        }
                        placeholder="0.00"
                      />
                    </Field>
                  )}
                {modal.kind === 'asset' && newCategory === 'gold' && (
                  <>
                    <Field label={tr('贵金属品种')}>
                      <select name="metalType">
                        <option value="gold">{tr('黄金')}</option>
                        <option value="silver">{tr('白银')}</option>
                      </select>
                    </Field>
                    <Field label={tr('重量（克）')}>
                      <input
                        name="metalGrams"
                        required
                        inputMode="decimal"
                        pattern="(0|[1-9][0-9]{0,15})([.][0-9]{1,8})?"
                      />
                    </Field>
                    <Field label={tr('买入价（每克，选填）')}>
                      <input
                        name="metalCostPerGram"
                        inputMode="decimal"
                        pattern="(0|[1-9][0-9]{0,11})([.][0-9]{1,12})?"
                      />
                    </Field>
                    <p className="muted">
                      {tr('按克数添加，参考价自动估值；缺少报价时显示待估值，不计为已知零价值。')}
                    </p>
                  </>
                )}
                {!modal.quick &&
                  ['account', 'asset', 'debt', 'revision', 'correction'].includes(modal.kind) && (
                    <Field label={tr('记录时间（UTC+8）')}>
                      <input
                        type={'datetime-local'}
                        name="date"
                        required
                        min={'1900-01-01T00:00'}
                        max={nowMinute()}
                        defaultValue={modal.h?.time || nowMinute()}
                      />
                    </Field>
                  )}
                {['revision', 'correction'].includes(modal.kind) &&
                  modal.p?.kind === 'account' &&
                  modal.p.side === 'liability' && (
                    <p className="muted">
                      {tr('负数表示欠款，正数表示溢缴存款；溢缴部分计入总资产。')}
                    </p>
                  )}
                {modal.kind === 'revision' && modal.quick && modal.p?.side === 'liability' && (
                  <>
                    <div className="actions quick-repayment-actions">
                      {canQuickRepay(modal.p) && (
                        <button
                          type="button"
                          className="primary"
                          disabled={busy}
                          onClick={() =>
                            setModal({ kind: 'quick-repayment', p: modal.p, quick: true })
                          }
                        >
                          {tr('还款')}
                        </button>
                      )}
                      <button
                        type="button"
                        className="secondary"
                        disabled={busy}
                        onClick={() =>
                          void act(() => markQuickRepayment(modal.p!), tr('还款标记已保存'))
                        }
                      >
                        {tr(
                          isPaidForMonth(modal.p, repaymentMonth)
                            ? '取消本月已还款'
                            : '标记本月已还款',
                        )}
                      </button>
                    </div>
                    <p className="muted">
                      {tr('还款会更新双方余额；月份标记只记录本月已处理，不改变金额。')}
                    </p>
                  </>
                )}
                {modal.kind === 'revision' && (
                  <>
                    <Field label={tr('变更原因')}>
                      <select
                        name="reason"
                        defaultValue={modal.p?.kind === 'asset' ? 'valuation' : 'balance'}
                      >
                        <option value="balance">{tr('余额更新')}</option>
                        <option value="valuation">{tr('估值更新')}</option>
                        {modal.p?.side === 'liability' && (
                          <option value="repayment">{tr('还款（填写还款后欠款）')}</option>
                        )}
                      </select>
                    </Field>
                    <p className="muted">
                      {tr(
                        '填写更新后的余额或剩余欠款，每次保存会新增历史。已有错误记录请在历史中更正。',
                      )}
                    </p>
                  </>
                )}
                {modal.kind === 'correction' && (
                  <p className="notice warning">
                    {tr('这将修改选中的历史金额并重算后续变化，请确认日期和余额。')}
                  </p>
                )}
                {['account', 'asset', 'debt', 'edit'].includes(modal.kind) && (
                  <details className="position-options" open={modal.kind === 'edit'}>
                    <summary>
                      {tr(
                        modal.kind === 'account' || modal.p?.kind === 'account'
                          ? '分组、图标和显示设置'
                          : '统计和显示设置',
                      )}
                    </summary>
                    <label className="check-line">
                      <input
                        name="included"
                        type="checkbox"
                        defaultChecked={modal.p?.included !== false}
                      />
                      {tr('计入资产总览')}
                    </label>
                    <p className="muted">
                      {tr('取消后不参与资产、负债及净资产轨迹，仍可管理和转账。')}
                    </p>
                    <label className="check-line">
                      <input name="hidden" type="checkbox" defaultChecked={modal.p?.hidden} />
                      {tr('隐藏此项目（密码验证后可查看和编辑）')}
                    </label>
                    {(modal.kind === 'account' || modal.p?.kind === 'account') && (
                      <>
                        <IconPicker
                          key={modal.p?.id || 'new-account'}
                          initialId={modal.p?.iconId}
                        />
                        <Field label={tr('账户分组')}>
                          <input
                            name="groupName"
                            maxLength={60}
                            defaultValue={modal.p?.groupName || ''}
                            list="account-groups"
                            placeholder={tr('例如：日常、消费、理财')}
                          />
                          <datalist id="account-groups">
                            {groups.filter(Boolean).map((g) => (
                              <option key={g} value={g} />
                            ))}
                          </datalist>
                        </Field>
                      </>
                    )}
                  </details>
                )}
                {modal.kind === 'links' ? (
                  <div className="link-options">
                    {linkOptions.length ? (
                      linkOptions.map((p) => (
                        <label key={p.id}>
                          <input
                            type="checkbox"
                            name="targetIds"
                            value={p.id}
                            defaultChecked={modal.p!.outgoing.some((l) => l.targetId === p.id)}
                          />
                          {p.name} · {tr(labels[p.kind])}
                        </label>
                      ))
                    ) : (
                      <p>{tr('请先创建账户或独立资产。')}</p>
                    )}
                  </div>
                ) : (
                  modal.kind !== 'reveal' && (
                    <OptionalNote
                      initial={modal.h?.notes ?? (modal.kind === 'edit' ? modal.p?.notes : '')}
                    />
                  )
                )}
              </div>
              <div className="modal-actions">
                <button
                  className="secondary"
                  type="button"
                  disabled={busy}
                  onClick={() => setModal(modal.resume ?? null)}
                >
                  {tr('取消')}
                </button>
                <button className="primary" disabled={busy}>
                  {busy
                    ? tr('正在保存…')
                    : modal.kind === 'correction'
                      ? tr('确认更正')
                      : tr('保存')}
                </button>
              </div>
            </form>
          )}
        </Modal>
      )}
      {draftId && (
        <AgentDrafts
          readOnly={!canWrite}
          initialId={draftId}
          close={() => {
            setDraftId(null);
            const url = new URL(location.href);
            url.searchParams.delete('agent_operation');
            if (url.pathname === '/agent/operation') url.pathname = '/';
            history.replaceState(null, '', url.pathname + url.search + url.hash);
          }}
          changed={() => void load()}
        />
      )}
    </div>,
  );
}
