import { useState } from 'react';
import {
  Banknote,
  Car,
  Coins,
  CreditCard,
  HandCoins,
  House,
  Landmark,
  TrendingUp,
  Wallet,
  type LucideIcon,
} from 'lucide-react';
import { iconUrl, type Position } from './api';

const icons: Record<string, LucideIcon> = {
  bank: Landmark,
  cash: Banknote,
  credit_card: CreditCard,
  investment: TrendingUp,
  loan: HandCoins,
  gold: Coins,
  commemorative_coin: Coins,
  commemorative_note: Banknote,
  property: House,
  mortgage: House,
  vehicle: Car,
  car_loan: Car,
};

export function PositionIcon({ position }: { position: Position }) {
  const [failed, setFailed] = useState('');
  const Icon = icons[position.category] ?? (position.kind === 'debt' ? HandCoins : Wallet);
  const id = position.iconId;
  return (
    <span className="position-icon" aria-hidden="true">
      {id && id !== failed ? (
        <img src={iconUrl(id)} alt="" onError={() => setFailed(id)} />
      ) : (
        <Icon />
      )}
    </span>
  );
}
