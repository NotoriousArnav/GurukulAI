import katex from 'katex';

function escapeHtml(value: string): string {
	return value
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/"/g, '&quot;')
		.replace(/'/g, '&#39;');
}

/** Only http(s), mailto, anchors and relative links may become anchors. */
function safeHref(raw: string): string | null {
	const value = raw.trim();
	if (!value) return null;
	return /^(https?:\/\/|mailto:|#|\/|\.\/|\.\.\/)/i.test(value) ? value : null;
}

/** Only http(s), root-relative and dot-relative URLs may become images. */
function safeImageSrc(raw: string): string | null {
	const value = raw.trim();
	if (!value) return null;
	return /^(https?:\/\/|\.{1,2}\/|\/(?!\/))/i.test(value) ? value : null;
}

const CODE_MARK = '\u0000';
const MATH_MARK = '\u0001';
const IMAGE_MARK = '\u0002';

// Image URLs may contain balanced parentheses (presigned URLs rarely do, but
// `javascript:alert(1)` should be consumed whole so no stray text is left).
const IMAGE_URL = String.raw`(?:[^()\s]|\([^()\s]*\))+`;
const INLINE_IMAGE_RE = new RegExp(
	String.raw`!\[([^\]]*)\]\(\s*(${IMAGE_URL})\s*(?:"([^"]*)")?\s*\)`,
	'g'
);
const FIGURE_RE = new RegExp(
	String.raw`^!\[([^\]]*)\]\(\s*(${IMAGE_URL})\s*(?:"([^"]*)")?\s*\)$`
);

type MathItem = { tex: string; display: boolean };
type ImageItem = { alt: string; src: string; title: string };

type InlineStore = {
	codes: string[];
	maths: MathItem[];
	images: ImageItem[];
};

function mark(marker: string, index: number): string {
	return `${marker}${index}${marker}`;
}

function markPattern(marker: string): RegExp {
	return new RegExp(`${marker}(\\d+)${marker}`, 'g');
}

/**
 * KaTeX renders synchronously and is SSR-safe. `throwOnError: false` keeps a
 * malformed formula from breaking the whole lesson; `trust: false` blocks
 * `\href` / `\htmlClass` style escapes.
 */
function renderMath(tex: string, displayMode: boolean): string {
	try {
		return katex.renderToString(tex, {
			displayMode,
			throwOnError: false,
			strict: false,
			trust: false
		});
	} catch {
		return `<code>${escapeHtml(tex)}</code>`;
	}
}

/**
 * Pulls code spans, images and math out of a raw line before HTML escaping.
 * TeX must never be escaped (`$a < b$` would corrupt to `&lt;`), and image
 * URLs are presigned, so they contain `&` that must survive unescaped.
 */
function protectInlineSyntax(raw: string, store: InlineStore): string {
	let text = raw.replace(/`([^`]+)`/g, (_match, code: string) => {
		store.codes.push(code);
		return mark(CODE_MARK, store.codes.length - 1);
	});

	text = text.replace(INLINE_IMAGE_RE, (_match, alt: string, src: string, title: string) => {
		store.images.push({ alt, src, title: title ?? '' });
		return mark(IMAGE_MARK, store.images.length - 1);
	});

	// \( ... \) is explicit inline math, always safe to render.
	text = text.replace(/\\\((.+?)\\\)/g, (_match, tex: string) => {
		store.maths.push({ tex, display: false });
		return mark(MATH_MARK, store.maths.length - 1);
	});

	// $ ... $ is only math when it plausibly contains TeX. This keeps currency
	// ("$5 and $10") literal. Lookarounds prevent matching across `$$` markers.
	text = text.replace(
		/(?<![\\$])\$(?![\s$])([^$\n]+?)(?<![\s\\$])\$(?!\d)/g,
		(match, tex: string) => {
			if (!/[A-Za-z\\^_=]/.test(tex)) return match;
			store.maths.push({ tex, display: false });
			return mark(MATH_MARK, store.maths.length - 1);
		}
	);

	return text;
}

function resolveToText(value: string, store: InlineStore): string {
	return value
		.replace(markPattern(CODE_MARK), (_match, index: string) => store.codes[Number(index)] ?? '')
		.replace(markPattern(MATH_MARK), (_match, index: string) => store.maths[Number(index)]?.tex ?? '')
		.replace(markPattern(IMAGE_MARK), (_match, index: string) => store.images[Number(index)]?.alt ?? '');
}

/** Handles **strong**, *em* and ***both*** with nested spans. */
function emphasis(text: string): string {
	text = text.replace(
		/\*\*\*([\s\S]+?)\*\*\*/g,
		(_match, inner: string) => `<strong><em>${emphasis(inner)}</em></strong>`
	);
	text = text.replace(
		/\*\*([\s\S]+?)\*\*/g,
		(_match, inner: string) => `<strong>${emphasis(inner)}</strong>`
	);
	return text.replace(
		/(^|[^*])\*([^*\s][^*]*?)\*(?!\*)/g,
		(_match, lead: string, inner: string) => `${lead}<em>${emphasis(inner)}</em>`
	);
}

function restorePlaceholders(text: string, store: InlineStore): string {
	let html = text.replace(markPattern(IMAGE_MARK), (_match, index: string) => {
		const item = store.images[Number(index)];
		if (!item) return '';
		const src = safeImageSrc(item.src);
		if (!src) return item.alt ? escapeHtml(item.alt) : '';
		const title = item.title ? ` title="${escapeHtml(item.title)}"` : '';
		return `<img class="wf-inline-img" src="${escapeHtml(src)}" alt="${escapeHtml(item.alt)}"${title} loading="lazy" decoding="async" />`;
	});

	html = html.replace(markPattern(MATH_MARK), (_match, index: string) => {
		const item = store.maths[Number(index)];
		if (!item) return '';
		return `<span class="wf-math">${renderMath(item.tex, item.display)}</span>`;
	});

	return html.replace(
		markPattern(CODE_MARK),
		(_match, index: string) => `<code>${escapeHtml(store.codes[Number(index)] ?? '')}</code>`
	);
}

function inline(value: string, store: InlineStore): string {
	let text = emphasis(value);
	text = text.replace(
		/\[([^\]]+)\]\(([^)\s]+)\)/g,
		(_match, label: string, href: string) => {
			const safe = safeHref(href);
			if (!safe) return label;
			return `<a href="${safe}" target="_blank" rel="noopener noreferrer">${label}</a>`;
		}
	);
	return restorePlaceholders(text, store);
}

function cleanHeading(value: string): string {
	return value
		.replace(/\\\(|\\\)|\$\$?/g, '')
		.replace(/[*`_]/g, '')
		.trim();
}

function createSlugger() {
	const seen = new Set<string>();
	return (title: string): string => {
		const base =
			cleanHeading(title)
				.toLowerCase()
				.replace(/[^a-z0-9]+/g, '-')
				.replace(/(^-|-$)/g, '') || 'section';
		let slug = base;
		let counter = 2;
		while (seen.has(slug)) {
			slug = `${base}-${counter}`;
			counter += 1;
		}
		seen.add(slug);
		return slug;
	};
}

function splitTableRow(line: string): string[] {
	return line
		.trim()
		.replace(/^\|/, '')
		.replace(/\|$/, '')
		.split('|')
		.map((cell) => cell.trim());
}

function isTableSeparator(line: string): boolean {
	const cells = splitTableRow(line);
	return cells.length > 0 && cells.every((cell) => /^:?-{2,}:?$/.test(cell));
}

/**
 * Reads a display-math block starting at `index` from raw lines.
 * Supports `$$ ... $$` and `\[ ... \]`, single-line or multi-line.
 */
function readBlockMath(
	lines: string[],
	index: number
): { tex: string; next: number } | null {
	const opening = lines[index].trim();
	const pairs: Array<[string, string]> = [
		['$$', '$$'],
		['\\[', '\\]']
	];

	for (const [open, close] of pairs) {
		if (!opening.startsWith(open)) continue;
		const rest = opening.slice(open.length);
		if (rest.trimEnd().endsWith(close) && rest.trim()) {
			const tex = rest.slice(0, rest.lastIndexOf(close)).trim();
			return tex ? { tex, next: index + 1 } : null;
		}
		const body: string[] = [];
		let cursor = index + 1;
		while (cursor < lines.length) {
			const line = lines[cursor].trim();
			if (line.endsWith(close)) {
				body.push(line.slice(0, line.lastIndexOf(close)));
				const tex = [rest, ...body].join('\n').trim();
				return tex ? { tex, next: cursor + 1 } : null;
			}
			body.push(lines[cursor]);
			cursor += 1;
		}
		return null; // Unterminated block: leave it to the paragraph renderer.
	}
	return null;
}

/**
 * Small, dependency-free markdown renderer for generated lesson content.
 * Supports headings, paragraphs, lists, hard line breaks, fenced code,
 * blockquotes, tables, horizontal rules, images and KaTeX math. Inline syntax
 * is extracted before HTML escaping, so the result is safe to inject.
 */
export function renderMarkdown(markdown: string): string {
	const lines = (markdown || '').replace(/\r\n/g, '\n').split('\n');
	const html: string[] = [];
	const slug = createSlugger();
	let list: 'ul' | 'ol' | null = null;
	let paragraph: string[] = [];

	function prepare(raw: string): { trimmed: string; store: InlineStore } {
		const store: InlineStore = { codes: [], maths: [], images: [] };
		const protectedText = protectInlineSyntax(raw.trimEnd(), store);
		return { trimmed: escapeHtml(protectedText).trim(), store };
	}

	function closeParagraph() {
		if (paragraph.length) {
			html.push(`<p>${paragraph.join(' ')}</p>`);
			paragraph = [];
		}
	}

	function closeList() {
		if (list) {
			html.push(`</${list}>`);
			list = null;
		}
	}

	let index = 0;
	while (index < lines.length) {
		const rawLine = lines[index];
		const rawTrimmed = rawLine.trim();

		// Fenced code block: content is escaped verbatim, never inline-formatted.
		const fence = /^(`{3,}|~{3,})\s*([\w#+.-]*)\s*$/.exec(rawTrimmed);
		if (fence) {
			closeParagraph();
			closeList();
			const marker = fence[1][0];
			const language = fence[2];
			const closing = new RegExp(`^\\s*${marker}{3,}\\s*$`);
			const body: string[] = [];
			index += 1;
			while (index < lines.length && !closing.test(lines[index])) {
				body.push(escapeHtml(lines[index]));
				index += 1;
			}
			if (index < lines.length) index += 1; // consume closing fence
			const className = language ? ` class="language-${language}"` : '';
			html.push(`<pre><code${className}>${body.join('\n')}</code></pre>`);
			continue;
		}

		// Display math block.
		const blockMath = readBlockMath(lines, index);
		if (blockMath) {
			closeParagraph();
			closeList();
			html.push(`<div class="wf-math-block">${renderMath(blockMath.tex, true)}</div>`);
			index = blockMath.next;
			continue;
		}

		// A line that is only an image becomes a figure.
		const figure = FIGURE_RE.exec(rawTrimmed);
		if (figure) {
			closeParagraph();
			closeList();
			const [, alt, src, title] = figure;
			const safe = safeImageSrc(src);
			if (safe) {
				const caption = title ? `<figcaption>${escapeHtml(title)}</figcaption>` : '';
				html.push(
					`<figure class="wf-figure"><img src="${escapeHtml(safe)}" alt="${escapeHtml(alt)}" loading="lazy" decoding="async" />${caption}</figure>`
				);
			}
			index += 1;
			continue;
		}

		if (!rawTrimmed) {
			closeParagraph();
			closeList();
			index += 1;
			continue;
		}

		const { trimmed, store } = prepare(rawLine);

		const heading = /^(#{1,6})\s+(.*)$/.exec(trimmed);
		if (heading) {
			closeParagraph();
			closeList();
			const level = heading[1].length;
			const id = slug(resolveToText(heading[2], store));
			html.push(`<h${level} id="${id}">${inline(heading[2], store)}</h${level}>`);
			index += 1;
			continue;
		}

		// Horizontal rule: three or more of the same marker, alone on a line.
		if (/^([-*_])\1{2,}$/.test(rawTrimmed.replace(/\s+/g, ''))) {
			closeParagraph();
			closeList();
			html.push('<hr />');
			index += 1;
			continue;
		}

		// Blockquote (may span consecutive quoted lines). Note the leading ">"
		// is already escaped to "&gt;" at this point.
		if (/^&gt;\s?/.test(trimmed)) {
			closeParagraph();
			closeList();
			const quote: string[] = [];
			while (index < lines.length) {
				const quoted = prepare(lines[index]);
				if (!/^&gt;\s?/.test(quoted.trimmed)) break;
				quote.push(inline(quoted.trimmed.replace(/^&gt;\s?/, ''), quoted.store));
				index += 1;
			}
			html.push(`<blockquote><p>${quote.join(' ')}</p></blockquote>`);
			continue;
		}

		// Pipe table: a header row followed by a separator row.
		if (rawTrimmed.includes('|') && index + 1 < lines.length) {
			const nextLine = prepare(lines[index + 1]).trimmed;
			if (nextLine.includes('|') && isTableSeparator(nextLine)) {
				closeParagraph();
				closeList();
				const header = prepare(lines[index]);
				const headerCells = splitTableRow(header.trimmed);
				const rows: string[][] = [];
				index += 2;
				while (index < lines.length) {
					const row = prepare(lines[index]);
					if (!row.trimmed || !row.trimmed.includes('|')) break;
					rows.push(
						splitTableRow(row.trimmed).map((cell) => inline(cell, row.store))
					);
					index += 1;
				}
				const head = headerCells
					.map((cell) => `<th>${inline(cell, header.store)}</th>`)
					.join('');
				const body = rows
					.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join('')}</tr>`)
					.join('');
				html.push(`<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`);
				continue;
			}
		}

		const unordered = /^[-*+]\s+(.*)$/.exec(trimmed);
		if (unordered) {
			closeParagraph();
			if (list !== 'ul') {
				closeList();
				list = 'ul';
				html.push('<ul>');
			}
			html.push(`<li>${inline(unordered[1], store)}</li>`);
			index += 1;
			continue;
		}

		const ordered = /^\d+[.)]\s+(.*)$/.exec(trimmed);
		if (ordered) {
			closeParagraph();
			if (list !== 'ol') {
				closeList();
				list = 'ol';
				html.push('<ol>');
			}
			html.push(`<li>${inline(ordered[1], store)}</li>`);
			index += 1;
			continue;
		}

		// Paragraph line. Two trailing spaces (or a trailing backslash) mark a
		// hard break, e.g. the "Level / Language / Duration" metadata block.
		closeList();
		const hardBreak = / {2,}$/.test(rawLine) || /\\$/.test(rawLine);
		paragraph.push(hardBreak ? `${inline(trimmed, store)}<br />` : inline(trimmed, store));
		index += 1;
	}

	closeParagraph();
	closeList();
	return html.join('\n');
}

/**
 * Inline-only rendering for quiz questions, options and explanations.
 * Never emits block elements (no `<p>`), so it can sit inside buttons.
 */
export function renderInlineMarkdown(value: string): string {
	if (!value) return '';
	const store: InlineStore = { codes: [], maths: [], images: [] };
	const protectedText = protectInlineSyntax(value, store);
	return restorePlaceholders(emphasis(escapeHtml(protectedText).trim()), store);
}

export type Chapter = {
	title: string;
	id: string;
};

function normalizeTitle(value: string): string {
	return value
		.replace(/[*`_#$\\(){}\[\]]/g, '')
		.replace(/\s+/g, ' ')
		.trim()
		.toLowerCase();
}

/**
 * Drops a leading `# Title` heading when it merely repeats the lesson title,
 * so the cover page does not immediately repeat itself in the body.
 */
export function stripLeadingTitle(markdown: string, title: string): string {
	const match = /^\s*#\s+([^\n]+)\n+/.exec(markdown || '');
	if (!match) return markdown;
	return normalizeTitle(match[1]) === normalizeTitle(title)
		? markdown.slice(match[0].length)
		: markdown;
}

export function extractChapters(markdown: string): Chapter[] {
	const chapters: Chapter[] = [];
	const slug = createSlugger();
	for (const line of (markdown || '').split('\n')) {
		const match = /^##\s+(.+)$/.exec(line.trim());
		if (!match) continue;
		const title = cleanHeading(match[1]);
		if (!title) continue;
		chapters.push({ title, id: slug(title) });
	}
	return chapters;
}
