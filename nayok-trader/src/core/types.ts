export type TileKind = 'g' | 'r' | 'w'; // grass, road, water

export type BuildingKind =
  | 'house' | 'shop' | 'noodle' | 'mart'
  | 'govhouse' | 'vault' | 'ruin'
  | 'park' | 'police' | 'school' | 'market' | 'temple' | 'hospital';

export interface Building {
  id: number;
  kind: BuildingKind;
  x: number;
  y: number;
  /** Citizen who owns it (shops), or null for public buildings. */
  owner: number | null;
  name: string;
  /** Variation for colours and height. */
  look: number;
}

export type Trait = 'hardworking' | 'lazy' | 'thrifty' | 'spender' | 'bold' | 'calm' | 'grumpy' | 'social';

/** The five faces the player gets to know. */
export type Role = 'noodle' | 'gossip' | 'secretary' | 'boss' | 'reporter';

export interface Citizen {
  id: number;
  role?: Role;
  name: string;
  home: number | null;
  /** Building id, 'win' for a motorbike taxi rider, or null when jobless. */
  job: number | 'win' | null;
  money: number;
  happiness: number;
  traits: Trait[];
  look: number;
}

export type Session = 'asia' | 'london' | 'newyork' | 'other';

export interface Trade {
  id: string;
  /** Local time, `YYYY-MM-DDTHH:mm`. */
  at: string;
  pnl: number;
  /** Id of an EntryTag, or null when none was picked. */
  entry: string | null;
  pair: string;
  session: Session;
  hasImage: boolean;
}

/** A trade-entry button the player created, e.g. BB or OB. */
export interface EntryTag {
  id: string;
  name: string;
  hidden: boolean;
}

/** Money moved in (+) or out (-) of the real account. Not a trading result. */
export interface Flow {
  id: string;
  at: string;
  amount: number;
}

export type PolicyId = 'nightmarket' | 'freebus' | 'lowtax' | 'hightax' | 'freeschool' | 'cleancity';

export interface NewsItem {
  at: number;
  text: string;
}

export interface GameState {
  version: 1;
  countryName: string;
  currency: string;
  createdAt: number;
  startBalance: number;
  trades: Trade[];
  flows: Flow[];
  tags: EntryTag[];
  pairs: string[];
  /** Days the player reported in, keyed `YYYY-MM-DD`. */
  checkins: Record<string, 'trade' | 'none'>;
  missStreak: number;
  /** Day of the last newspaper the player opened. */
  paperSeen: string;
  trust: number;
  budget: number;
  pendingTax: number;
  policies: PolicyId[];
  tiles: string[];
  buildings: Building[];
  citizens: Citizen[];
  news: NewsItem[];
  nextId: number;
  seed: number;
  /** Start of the last simulated hour (epoch ms). */
  lastHour: number;
}
