import { fireEvent, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { mockApi, page } from '../test/mockApi'
import { renderRoute } from '../test/renderWithProviders'

describe('CategoriesPage', () => {
  it('lists the categories of the chosen kind with their counts', async () => {
    const requests = mockApi({
      '/api/v1/categories': () =>
        page([
          { slug: 'bug-hunting', name: 'Bug hunting', count: 3 },
          { slug: 'qa', name: 'QA', count: 1 },
        ]),
    })
    renderRoute('/agents')

    const link = await screen.findByRole('link', { name: /Bug hunting\s*3 Agents/ })
    expect(link).toHaveAttribute('href', '/agents/categories/bug-hunting')
    expect(screen.getByRole('link', { name: /QA\s*1 Agent$/ })).toBeVisible()
    const url = requests[0]
    expect(url?.searchParams.get('kind')).toBe('agent')
  })

  it('filters categories by model family', async () => {
    const requests = mockApi({
      '/api/v1/categories': () => page([{ slug: 'qa', name: 'QA', count: 1 }]),
    })
    renderRoute('/skills')
    await screen.findByRole('link', { name: /QA/ })

    fireEvent.change(screen.getByLabelText('Made for'), { target: { value: 'deepseek' } })

    expect(await screen.findByRole('link', { name: /QA/ })).toHaveAttribute(
      'href',
      '/skills/categories/qa?model=deepseek',
    )
    const lastUrl = requests.at(-1)
    expect(lastUrl?.searchParams.get('model_family')).toBe('deepseek')
  })

  it('shows an empty state when nothing is indexed', async () => {
    mockApi({ '/api/v1/categories': () => page([]) })
    renderRoute('/skills')

    expect(await screen.findByText('No skills have been indexed yet.')).toBeVisible()
  })

  it('shows an error state when the API fails', async () => {
    mockApi({ '/api/v1/categories': () => new Response(null, { status: 500 }) })
    renderRoute('/skills')

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong')
  })

  it('shows a loading state', () => {
    mockApi({ '/api/v1/categories': () => new Promise(() => undefined) as never })
    renderRoute('/skills')

    expect(screen.getByText('Loading categories…')).toBeVisible()
  })
})
