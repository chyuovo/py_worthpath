import { t } from './i18n';
import type { Position, User } from './api';

export const categories: Record<string, [string, string][]> = {
  account: [
    ['bank', '银行账户'],
    ['cash', '现金'],
    ['investment', '投资账户'],
    ['credit_card', '信用卡'],
    ['loan', '贷款账户'],
    ['other', '其他'],
  ],
  asset: [
    ['cash', '现金'],
    ['property', '房产'],
    ['vehicle', '车辆'],
    ['gold', '贵金属'],
    ['commemorative_coin', '纪念币'],
    ['commemorative_note', '纪念钞'],
    ['other', '其他资产'],
  ],
  debt: [
    ['mortgage', '房贷'],
    ['car_loan', '车贷'],
    ['personal', '个人借款'],
    ['other', '其他债务'],
  ],
};

export function classification(p: Position) {
  const category = t(categories[p.kind]?.find(([key]) => key === p.category)?.[1] || p.category);
  const type =
    p.kind === 'debt'
      ? p.side === 'asset'
        ? '借款（待收）'
        : '欠款（待还）'
      : p.side === 'asset'
        ? '资产'
        : p.kind === 'account' && p.amount.startsWith('-')
          ? '溢缴存款'
          : '负债';
  return category + ' · ' + t(type) + (p.archived ? t(' · 已归档') : '');
}

export function excluded(p: Position, user: User) {
  return p.included === false || (p.kind === 'asset' && user.includeIndependentAssets === false);
}
