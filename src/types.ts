export type TabId = 'home' | 'search' | 'profile';

export type ThemeMode = 'light' | 'dark';

export type ProfileStatusKind =
  | 'scammer'
  | 'suspicious'
  | 'guarantor'
  | 'verified'
  | 'vouched'
  | 'unverified';

export interface ProfileLookupResult {
  found: boolean;
  query: string;
  targetKey: string;
  userId: number | null;
  username: string;
  extraUsernames: string[];
  fullName: string;
  avatarUrl?: string;
  isPremium: boolean;
  status: ProfileStatusKind;
  statusLabel: string;
  statusDescription: string;
  trustScore: number;
  likes: number;
  dislikes: number;
  viewerVote: 'like' | 'dislike' | null;
  hideReputation: boolean;
  hideVoteButtons: boolean;
  checksCount: number;
  reportDeepLink: string;
  scamRecord: {
    id: number;
    reason: string;
    damage: string;
    proof: string;
    proofUrl: string;
    addedAt: string;
    entryType: 'scammer' | 'suspicious';
  } | null;
  guarantorRecord: {
    id: number;
    note: string;
    proofUrl: string;
    addedAt: string;
    roleType: 'guarantor' | 'verified';
  } | null;
  vouchRecord: {
    guarantorName: string;
    guarantorUsername: string;
    catalogTitle: string;
    limitText: string;
  } | null;
  pro: {
    active: boolean;
    expiresAt: number;
    prefix: string;
    emojiChar: string;
    bgType: string;
    bgValue: string;
  };
  volunteer: {
    active: boolean;
    approvedCount: number;
    repEarned: number;
  } | null;
}

export interface HealthStats {
  scammers: number;
  guarantors: number;
  checks: number;
}

export interface HealthStatus {
  firestoreConfigured: boolean;
  firestoreConnected: boolean;
  botTokenConfigured: boolean;
  syncError: string | null;
  stats: HealthStats;
}
