import { useState, type FormEvent } from 'react';
import { ArrowRight, Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { Brand } from './Brand';
import { t, LanguagePicker } from './i18n';
import { savedLogin } from './login-preferences';

type Props = {
  registering: boolean;
  remember: boolean;
  error: string;
  busy: boolean;
  submit: (event: FormEvent<HTMLFormElement>) => void;
  toggleMode: () => void;
  setRemember: (remember: boolean) => void;
};

export function AuthScreen({
  registering,
  remember,
  error,
  busy,
  submit,
  toggleMode,
  setRemember,
}: Props) {
  const [username, setUsername] = useState(() => (registering ? '' : savedLogin().username));
  const [showPassword, setShowPassword] = useState(false);
  return (
    <main className="auth-layout">
      <header>
        <Brand />
        <LanguagePicker />
      </header>
      <div className="auth-body">
        <section className="auth-story">
          <h1>
            {t('让每一步积累，')}
            <br />
            {t('都有清晰的方向。')}
          </h1>
          <p>{t('在一个空间里，连接你的账户、资产与债务。')}</p>
          <svg viewBox="0 0 600 230" aria-hidden="true">
            <defs>
              <linearGradient id="trail" x1="0" y1="0" x2="0" y2="1">
                <stop stopColor="currentColor" stopOpacity=".18" />
                <stop offset="1" stopColor="currentColor" stopOpacity="0" />
              </linearGradient>
              <path
                id="track"
                d="M0 181 C34 179 61 161 90 160 S146 183 182 148 S221 108 252 116 S301 158 340 116 S389 47 431 68 S495 118 558 28"
              />
            </defs>
            {[28, 72, 116, 160, 204].map((y) => (
              <path
                key={y}
                d={'M0 ' + y + 'h600'}
                stroke="currentColor"
                strokeOpacity=".15"
                strokeDasharray="4 6"
              />
            ))}
            <path
              d="M0 181 C34 179 61 161 90 160 S146 183 182 148 S221 108 252 116 S301 158 340 116 S389 47 431 68 S495 118 558 28 V230 H0 Z"
              fill="url(#trail)"
            />
            <use
              href="#track"
              stroke="currentColor"
              strokeWidth="4"
              fill="none"
              strokeLinecap="round"
            />
            <circle cx="558" cy="28" r="17" fill="currentColor" opacity=".12" />
            <circle
              cx="558"
              cy="28"
              r="8"
              fill="currentColor"
              stroke="var(--surface)"
              strokeWidth="3"
            />
          </svg>
        </section>
        <section className="auth-form">
          <h2>{t(registering ? '注册账号' : '欢迎回来')}</h2>
          <p className="muted">
            {t(registering ? '注册后即可创建自己的账本。' : '登录以查看你的资产与负债')}
          </p>
          <form key={String(registering)} onSubmit={submit} autoComplete="on">
            <label className="field">
              <span>{t('账号')}</span>
              <input
                name="username"
                required
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                disabled={busy}
                autoCapitalize="none"
                spellCheck={false}
                minLength={3}
                maxLength={64}
                placeholder={t('输入账号（至少 3 个字符）')}
              />
            </label>
            <div className="password-field">
              <label className="field">
                <span>{t('密码')}</span>
                <input
                  required
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete={registering ? 'new-password' : 'current-password'}
                  disabled={busy}
                  minLength={registering ? 10 : 1}
                  maxLength={72}
                  placeholder={t('输入密码')}
                />
              </label>
              <button
                className="icon"
                type="button"
                aria-label={t(showPassword ? '隐藏密码' : '显示密码')}
                aria-pressed={showPassword}
                onClick={() => setShowPassword(!showPassword)}
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {registering && (
              <>
                <p className="muted">{t('密码至少 10 个字符，最多 72 字节。')}</p>
                <label className="field">
                  <span>{t('确认密码')}</span>
                  <input
                    required
                    disabled={busy}
                    name="confirmation"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    minLength={10}
                    maxLength={72}
                  />
                </label>
              </>
            )}
            <label className="check-line">
              <input
                type="checkbox"
                disabled={busy}
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
              />
              {t('记住账号密码')}
            </label>
            {remember && (
              <p className="muted">{t('密码由浏览器密码管理器保存，下次登录可自动填充。')}</p>
            )}
            {error && (
              <p role="alert" className="auth-error">
                {t(error)}
              </p>
            )}
            <button className="primary full" disabled={busy}>
              {t(busy ? '正在处理…' : registering ? '注册并进入' : '登录')}
              <ArrowRight size={17} />
            </button>
          </form>
          <button
            type="button"
            className="text"
            disabled={busy}
            onClick={() => {
              setShowPassword(false);
              setUsername(registering ? savedLogin().username : '');
              toggleMode();
            }}
          >
            {t(registering ? '已有账号，返回登录' : '没有账号？注册账号')}
          </button>
          <p className="auth-privacy">
            <ShieldCheck size={15} />
            {t('个人数据按登录身份隔离')}
          </p>
        </section>
      </div>
    </main>
  );
}
