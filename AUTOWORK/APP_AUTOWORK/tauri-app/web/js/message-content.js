// Deliberately limited Markdown: text nodes only, never executable HTML.
export function renderMessageContent(container, source) {
  const parts = String(source).split(/```[^\n]*\n([\s\S]*?)```/g);
  parts.forEach((part, index) => {
    if (index % 2) {
      const pre = document.createElement('pre');
      const code = document.createElement('code');
      code.textContent = part;
      const copy = document.createElement('button');
      copy.type = 'button'; copy.textContent = 'Copiar código';
      copy.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(part); copy.textContent = 'Copiado'; }
        catch { copy.textContent = 'Cópia indisponível'; }
      });
      pre.append(code); container.append(copy, pre);
    } else {
      for (const line of part.split('\n')) {
        const heading = /^(#{1,3})\s+(.+)$/.exec(line);
        const row = document.createElement(heading ? `h${heading[1].length + 2}` : 'div');
        const text = heading ? heading[2] : line;
        text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).forEach(token => {
          const bold = token.startsWith('**') && token.endsWith('**');
          const code = token.startsWith('`') && token.endsWith('`');
          const node = document.createElement(bold ? 'strong' : code ? 'code' : 'span');
          node.textContent = bold ? token.slice(2,-2) : code ? token.slice(1,-1) : token;
          row.append(node);
        });
        if (!line) row.append(document.createElement('br'));
        container.append(row);
      }
    }
  });
}
