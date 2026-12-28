import type { ReportReason } from '../api/reports'

/** Why an item can be reported, in the order the form lists them. */
export const REPORT_REASONS: Record<ReportReason, { label: string; hint: string }> = {
  malicious: {
    label: 'Malicious or unsafe',
    hint: 'Steals data, runs harmful commands or hides instructions',
  },
  broken: { label: 'Broken or outdated', hint: 'Does not work, or needs something that is gone' },
  misleading: {
    label: 'Misleading or miscategorized',
    hint: 'The name, description or category do not match what it does',
  },
  inappropriate: { label: 'Spam or offensive', hint: 'Advertising, junk or offensive content' },
  copyright: {
    label: 'Copyright or license violation',
    hint: 'Copied without permission or against its license',
  },
}

export const REPORT_REASON_KEYS = Object.keys(REPORT_REASONS) as ReportReason[]

/** Longest text the API accepts. */
export const REPORT_MESSAGE_MAX_LENGTH = 200
