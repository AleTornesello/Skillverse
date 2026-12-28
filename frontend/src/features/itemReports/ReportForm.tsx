import { useId, useState, type SubmitEvent } from 'react'

import type { ItemKind } from '../../api/catalog'
import { ApiError } from '../../api/client'
import { type ReportReason, useCreateReport } from '../../api/reports'
import { REPORT_MESSAGE_MAX_LENGTH, REPORT_REASON_KEYS, REPORT_REASONS } from '../../lib/reports'

interface ReportFormProps {
  kind: ItemKind
  id: string
  onCancel: () => void
  onSent: () => void
}

function errorMessage(error: Error): string {
  if (error instanceof ApiError && error.code === 'rate_limited') return error.message
  return 'Could not send the report. Please try again.'
}

/** The reason for a report, and optional details in the visitor's own words. */
export function ReportForm({ kind, id, onCancel, onSent }: Readonly<ReportFormProps>) {
  const messageId = useId()
  const create = useCreateReport()
  const [reason, setReason] = useState<ReportReason>()
  const [message, setMessage] = useState('')

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (reason) create.mutate({ kind, item_id: id, reason, message }, { onSuccess: onSent })
  }

  return (
    <form className="report-form" onSubmit={submit}>
      <fieldset className="report-form__reasons">
        <legend className="visually-hidden">Reason</legend>
        {REPORT_REASON_KEYS.map((key) => (
          <label key={key} className="report-form__reason">
            <input
              type="radio"
              name="reason"
              required
              checked={reason === key}
              onChange={() => {
                setReason(key)
              }}
            />
            <span>
              {REPORT_REASONS[key].label}
              <span className="report-form__hint">{REPORT_REASONS[key].hint}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <div className="report-form__message">
        <label htmlFor={messageId}>Details (optional)</label>
        <textarea
          id={messageId}
          className="input"
          rows={3}
          maxLength={REPORT_MESSAGE_MAX_LENGTH}
          aria-describedby={`${messageId}-count`}
          value={message}
          onChange={(event) => {
            setMessage(event.target.value)
          }}
        />
        <span id={`${messageId}-count`} className="report-form__hint report-form__count">
          {message.length} of {REPORT_MESSAGE_MAX_LENGTH} characters
        </span>
      </div>
      {create.isError && (
        <p className="state--inline state--error" role="alert">
          {errorMessage(create.error)}
        </p>
      )}
      <div className="report-dialog__actions">
        <button type="button" className="btn btn--ghost" onClick={onCancel}>
          Cancel
        </button>
        <button type="submit" className="btn btn--primary" disabled={!reason || create.isPending}>
          {create.isPending ? 'Sending…' : 'Send report'}
        </button>
      </div>
    </form>
  )
}
