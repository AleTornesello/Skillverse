import type { Permission, UserRead } from '../api/auth'

/** One entry of the admin page's menu. */
export interface AdminSection {
  to: string
  label: string
  /** What the user needs to see it. */
  permission: Permission
  /** Outline of its 16x16 icon. */
  iconPath: string
}

const ADMIN_SECTIONS: AdminSection[] = [
  {
    to: '/admin/index-jobs',
    label: 'Index jobs',
    permission: 'index-jobs:read',
    iconPath: 'M13.5 8a5.5 5.5 0 1 1-1.6-3.9M13.5 2v2.75h-2.75M8 5v3l2 1.25',
  },
  {
    to: '/admin/scan-queries',
    label: 'Queries',
    permission: 'scan-queries:manage',
    iconPath: 'M11.5 7a4.5 4.5 0 1 1-9 0 4.5 4.5 0 0 1 9 0M10.25 10.25 13.5 13.5',
  },
  {
    to: '/admin/reports',
    label: 'Reports',
    permission: 'reports:manage',
    iconPath: 'M3.5 14V2.5M3.5 3h8.25L10 6l1.75 3H3.5',
  },
]

/** The admin sections a user may open, in menu order. Empty for normal users. */
export function adminSections(user: UserRead | null | undefined): AdminSection[] {
  return ADMIN_SECTIONS.filter(({ permission }) => user?.permissions.includes(permission))
}
