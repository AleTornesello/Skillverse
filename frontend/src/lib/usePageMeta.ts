import { useEffect } from 'react'

import { SITE_NAME, type PageMeta } from './pageMeta'

function setMeta(attribute: 'name' | 'property', key: string, content: string) {
  let element = document.head.querySelector<HTMLMetaElement>(`meta[${attribute}="${key}"]`)
  if (!element) {
    element = document.createElement('meta')
    element.setAttribute(attribute, key)
    document.head.append(element)
  }
  element.content = content
}

function setCanonical(href: string) {
  let link = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
  if (!link) {
    link = document.createElement('link')
    link.rel = 'canonical'
    document.head.append(link)
  }
  link.href = href
}

/**
 * Sets the tab title and the page's meta tags (description, canonical URL, Open Graph, Twitter
 * card) on each route, so search engines that run JavaScript and shares from the browser see
 * the page itself rather than the home page defaults of index.html.
 */
export function usePageMeta({ title, description, path }: PageMeta) {
  useEffect(() => {
    const url = new URL(path, window.location.origin).href
    document.title = `${title} | ${SITE_NAME}`
    setMeta('name', 'description', description)
    setMeta('property', 'og:title', title)
    setMeta('property', 'og:description', description)
    setMeta('property', 'og:url', url)
    setMeta('name', 'twitter:title', title)
    setMeta('name', 'twitter:description', description)
    setCanonical(url)
  }, [title, description, path])
}
