import { Button } from '../../shared/ui'
import { resolveLocale } from '../../shared/i18n'
import './candidate.css'

/**
 * Candidate link status cards (CAST-25). One centered status card covers
 * the deliberately grouped unavailable-link outcome (wrong address,
 * revoked, or inactive) and the closed-assessment outcome with its close
 * timestamp. The server outcome decides which card renders; no other
 * account's details are ever shown.
 *
 * Configured branding placeholder; the real hiring-team contact lands with
 * a later ticket, matching the BRAND_NAME precedent in App.
 */
export const CANDIDATE_SUPPORT_CONTACT = 'hiring.team@example.com'

const LOCALE = resolveLocale()

function StatusIcon({ closed }: { closed: boolean }) {
  return (
    <svg
      className="cast-candidate__status-icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      aria-hidden="true"
      focusable="false"
    >
      {closed ? (
        <path d="M12 3 2.5 20h19L12 3Zm0 7v4m0 3h.01" />
      ) : (
        <>
          <circle cx="12" cy="12" r="9" />
          <path d="M9 9l6 6m0-6-6 6" />
        </>
      )}
    </svg>
  )
}

interface LinkStatusCardProps {
  closed: boolean
  title: string
  description: string
  closedAt?: string | null
}

/**
 * The centered status card: status icon, explanation, and a hiring-team
 * action. A close timestamp, when present, is formatted in the applicable
 * locale and the visitor's time zone.
 */
export function LinkStatusCard({
  closed,
  title,
  description,
  closedAt,
}: LinkStatusCardProps) {
  const closedLabel = closedAt
    ? new Intl.DateTimeFormat(LOCALE, { dateStyle: 'long', timeStyle: 'short' })
        .format(new Date(closedAt))
    : null

  return (
    <div
      className={
        closed
          ? 'cast-candidate__status-card cast-candidate__status-card--closed'
          : 'cast-candidate__status-card'
      }
      role="status"
    >
      <StatusIcon closed={closed} />
      <h1 className="cast-candidate__status-title">{title}</h1>
      <p className="cast-candidate__status-description">{description}</p>
      {closedLabel ? (
        <p className="cast-candidate__status-description">
          This assessment closed on {closedLabel}.
        </p>
      ) : null}
      <Button
        onClick={() => {
          window.location.href = `mailto:${CANDIDATE_SUPPORT_CONTACT}`
        }}
      >
        Contact your hiring team
      </Button>
    </div>
  )
}

/** Unavailable-link card: wrong address, revoked, or inactive outcomes. */
export function UnavailableLinkCard() {
  return (
    <LinkStatusCard
      closed={false}
      title="Link not available"
      description="This assessment link is invalid, revoked, or no longer active. Your hiring team can issue a new invitation."
    />
  )
}

/** Closed-assessment card with caution treatment and the close timestamp. */
export function ClosedAssessmentCard({ closedAt }: { closedAt?: string | null }) {
  return (
    <LinkStatusCard
      closed
      title="This assessment is closed"
      description="The assessment window has ended, so it can no longer be opened. Contact your hiring team if you believe this is a mistake."
      closedAt={closedAt}
    />
  )
}
