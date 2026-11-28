// The RASSAD mark: an eye inside a shield, redrawn from the brand tile.
export default function Logo({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true" className="logo">
      <rect width="48" height="48" rx="12" fill="var(--color-navy)" />
      <path
        d="M24 8.5 36 13v9.5c0 8.2-5.1 14.3-12 17-6.9-2.7-12-8.8-12-17V13z"
        fill="none"
        stroke="var(--color-teal)"
        strokeWidth="2.4"
        strokeLinejoin="round"
      />
      <path d="M15.5 24c2.4-3.6 5.2-5.4 8.5-5.4s6.1 1.8 8.5 5.4c-2.4 3.6-5.2 5.4-8.5 5.4s-6.1-1.8-8.5-5.4z" fill="none" stroke="var(--color-teal)" strokeWidth="2.2" strokeLinejoin="round" />
      <circle cx="24" cy="24" r="2.6" fill="var(--color-teal)" />
    </svg>
  )
}
