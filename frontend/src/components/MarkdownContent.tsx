import Markdown from 'react-markdown'
import rehypeSanitize from 'rehype-sanitize'
import remarkGfm from 'remark-gfm'

/** Renders untrusted Markdown from a repository. Raw HTML is dropped and output sanitized. */
export function MarkdownContent({ children }: Readonly<{ children: string }>) {
  return (
    <div className="markdown">
      <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeSanitize]}>
        {children}
      </Markdown>
    </div>
  )
}
