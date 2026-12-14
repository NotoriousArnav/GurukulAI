import type { Lesson } from '#lib/planner';
import { stripLeadingTitle } from '#lib/markdown';

export type LessonExportMeta = {
	planTitle?: string;
	language?: string;
	level?: string;
};

function slugify(value: string): string {
	return (
		value
			.toLowerCase()
			.replace(/[^a-z0-9]+/g, '-')
			.replace(/(^-|-$)/g, '')
			.slice(0, 60) || 'lesson'
	);
}

export function lessonFileStem(lesson: Lesson): string {
	return `lesson-${lesson.order}-${slugify(lesson.title)}`;
}

export function saveBlob(blob: Blob, filename: string) {
	const url = URL.createObjectURL(blob);
	const anchor = document.createElement('a');
	anchor.href = url;
	anchor.download = filename;
	document.body.appendChild(anchor);
	anchor.click();
	anchor.remove();
	// Give the browser a tick to start the download before revoking.
	setTimeout(() => URL.revokeObjectURL(url), 4000);
}

/** Markdown is delivered verbatim: images keep whatever URL the gateway signed. */
export function downloadLessonMarkdown(lesson: Lesson) {
	const header = `# ${lesson.title}\n\n`;
	const body = lesson.markdown.startsWith('#') ? lesson.markdown : header + lesson.markdown;
	saveBlob(
		new Blob([body.trimEnd() + '\n'], { type: 'text/markdown;charset=utf-8' }),
		`${lessonFileStem(lesson)}.md`
	);
}

type Block =
	| { kind: 'heading'; level: number; text: string }
	| { kind: 'paragraph'; text: string }
	| { kind: 'bullets'; items: string[] }
	| { kind: 'numbers'; items: string[] }
	| { kind: 'quote'; text: string }
	| { kind: 'table'; header: string[]; rows: string[][] }
	| { kind: 'code'; text: string }
	| { kind: 'math'; tex: string }
	| { kind: 'image'; alt: string; src: string; caption: string }
	| { kind: 'hr' };

const IMAGE_LINE = /^!\[([^\]]*)\]\(\s*((?:[^()\s]|\([^()\s]*\))+)\s*(?:"([^"]*)")?\s*\)$/;

function splitRow(line: string): string[] {
	return line
		.trim()
		.replace(/^\|/, '')
		.replace(/\|$/, '')
		.split('|')
		.map((cell) => cell.trim());
}

function isSeparator(line: string): boolean {
	const cells = splitRow(line);
	return cells.length > 0 && cells.every((cell) => /^:?-{2,}:?$/.test(cell));
}

/** Same markdown subset the on-screen renderer supports, as block tokens. */
function parseBlocks(markdown: string): Block[] {
	const lines = (markdown || '').replace(/\r\n/g, '\n').split('\n');
	const blocks: Block[] = [];
	let paragraph: string[] = [];

	const flush = () => {
		if (paragraph.length) {
			blocks.push({ kind: 'paragraph', text: paragraph.join(' ') });
			paragraph = [];
		}
	};

	let index = 0;
	while (index < lines.length) {
		const raw = lines[index];
		const trimmed = raw.trim();

		const fence = /^(`{3,}|~{3,})\s*[\w#+.-]*\s*$/.exec(trimmed);
		if (fence) {
			flush();
			const marker = fence[1][0];
			const closing = new RegExp(`^\\s*${marker}{3,}\\s*$`);
			const body: string[] = [];
			index += 1;
			while (index < lines.length && !closing.test(lines[index])) {
				body.push(lines[index]);
				index += 1;
			}
			if (index < lines.length) index += 1;
			blocks.push({ kind: 'code', text: body.join('\n') });
			continue;
		}

		const blockMath = /^(\$\$|\\\[)\s*(.*)$/.exec(trimmed);
		if (blockMath) {
			const [open, close] = blockMath[1] === '$$' ? ['$$', '$$'] : ['\\[', '\\]'];
			const rest = blockMath[2];
			if (rest.endsWith(close) && rest.slice(0, -close.length).trim()) {
				blocks.push({ kind: 'math', tex: rest.slice(0, -close.length).trim() });
				index += 1;
				continue;
			}
			const body: string[] = [];
			let cursor = index + 1;
			while (cursor < lines.length && !lines[cursor].trim().endsWith(close)) {
				body.push(lines[cursor]);
				cursor += 1;
			}
			if (cursor < lines.length) {
				body.push(lines[cursor].trim().slice(0, -close.length));
				blocks.push({ kind: 'math', tex: [rest, ...body].join('\n').trim() });
				index = cursor + 1;
				continue;
			}
			index += 1;
			continue;
		}

		const image = IMAGE_LINE.exec(raw.trim());
		if (image) {
			flush();
			blocks.push({ kind: 'image', alt: image[1], src: image[2], caption: image[3] ?? '' });
			index += 1;
			continue;
		}

		if (!trimmed) {
			flush();
			index += 1;
			continue;
		}

		const heading = /^(#{1,6})\s+(.*)$/.exec(trimmed);
		if (heading) {
			flush();
			blocks.push({ kind: 'heading', level: heading[1].length, text: heading[2] });
			index += 1;
			continue;
		}

		if (/^([-*_])\1{2,}$/.test(trimmed.replace(/\s+/g, ''))) {
			flush();
			blocks.push({ kind: 'hr' });
			index += 1;
			continue;
		}

		if (/^>\s?/.test(trimmed)) {
			flush();
			const quote: string[] = [];
			while (index < lines.length && /^>\s?/.test(lines[index].trim())) {
				quote.push(lines[index].trim().replace(/^>\s?/, ''));
				index += 1;
			}
			blocks.push({ kind: 'quote', text: quote.join(' ') });
			continue;
		}

		if (trimmed.includes('|') && index + 1 < lines.length && isSeparator(lines[index + 1].trim())) {
			flush();
			const header = splitRow(trimmed);
			const rows: string[][] = [];
			index += 2;
			while (index < lines.length && lines[index].trim() && lines[index].includes('|')) {
				rows.push(splitRow(lines[index].trim()));
				index += 1;
			}
			blocks.push({ kind: 'table', header, rows });
			continue;
		}

		const bullet = /^[-*+]\s+(.*)$/.exec(trimmed);
		if (bullet) {
			flush();
			const items: string[] = [bullet[1]];
			index += 1;
			while (index < lines.length) {
				const next = /^[-*+]\s+(.*)$/.exec(lines[index].trim());
				if (!next) break;
				items.push(next[1]);
				index += 1;
			}
			blocks.push({ kind: 'bullets', items });
			continue;
		}

		const numbered = /^\d+[.)]\s+(.*)$/.exec(trimmed);
		if (numbered) {
			flush();
			const items: string[] = [numbered[1]];
			index += 1;
			while (index < lines.length) {
				const next = /^\d+[.)]\s+(.*)$/.exec(lines[index].trim());
				if (!next) break;
				items.push(next[1]);
				index += 1;
			}
			blocks.push({ kind: 'numbers', items });
			continue;
		}

		paragraph.push(trimmed);
		index += 1;
	}

	flush();
	return blocks;
}

const IMAGE_BYTES_LIMIT = 6 * 1024 * 1024;

type LoadedImage = { data: ArrayBuffer; width: number; height: number; type: 'png' | 'jpg' | 'gif' | 'bmp' };

async function loadImage(src: string): Promise<LoadedImage | null> {
	try {
		const response = await fetch(src, { mode: 'cors' });
		if (!response.ok) return null;
		const contentType = (response.headers.get('content-type') || '').toLowerCase();
		const data = await response.arrayBuffer();
		if (!data.byteLength || data.byteLength > IMAGE_BYTES_LIMIT) return null;

		let type: LoadedImage['type'] = 'png';
		if (contentType.includes('jpeg') || /\.jpe?g($|\?)/i.test(src)) type = 'jpg';
		else if (contentType.includes('gif')) type = 'gif';
		else if (contentType.includes('bmp')) type = 'bmp';
		else if (!contentType.includes('png') && !/\.png($|\?)/i.test(src)) return null;

		const dimensions = await new Promise<{ width: number; height: number } | null>((resolve) => {
			const blobUrl = URL.createObjectURL(new Blob([data], { type: contentType || 'image/png' }));
			const image = new Image();
			image.onload = () => {
				resolve({ width: image.naturalWidth, height: image.naturalHeight });
				URL.revokeObjectURL(blobUrl);
			};
			image.onerror = () => {
				resolve(null);
				URL.revokeObjectURL(blobUrl);
			};
			image.src = blobUrl;
		});
		if (!dimensions || !dimensions.width || !dimensions.height) return null;
		return { data, ...dimensions, type };
	} catch {
		return null;
	}
}

/**
 * Builds a real .docx locally: no backend round-trip, images embedded from
 * object storage, formulas kept as their LaTeX source (Word has no KaTeX).
 */
export async function downloadLessonDocx(lesson: Lesson, meta: LessonExportMeta = {}) {
	const docx = await import('docx');
	const {
		Document,
		Packer,
		Paragraph,
		TextRun,
		HeadingLevel,
		AlignmentType,
		BorderStyle,
		Table,
		TableRow,
		TableCell,
		ImageRun,
		WidthType,
		ShadingType
	} = docx;

	const BODY_FONT = 'Calibri';
	const MONO_FONT = 'Consolas';
	const INK = '1F2933';
	const MUTED = '5B6472';
	const RULE = 'CED4DE';

	const sizes = { body: 22, small: 18, h1: 34, h2: 28, h3: 24, h4: 22 };

	type RunStyle = { bold?: boolean; italics?: boolean; underline?: boolean; color?: string; mono?: boolean };

	const runs = (text: string, style: RunStyle = {}): InstanceType<typeof TextRun>[] => {
		const output: InstanceType<typeof TextRun>[] = [];
		const pattern =
			/(`[^`]+`|\$[^$\n]+\$|\*\*\*[^*]+\*\*\*|\*\*[^*]+\*\*|\*[^*\n]+\*|\[[^\]]+\]\([^)\s]+\))/g;
		let last = 0;
		let match: RegExpExecArray | null;
		const pushPlain = (value: string, extra: RunStyle = {}) => {
			if (!value) return;
			output.push(
				new TextRun({
					text: value,
					font: extra.mono || style.mono ? MONO_FONT : BODY_FONT,
					size: sizes.body,
					bold: extra.bold ?? style.bold,
					italics: extra.italics ?? style.italics,
					underline: (extra.underline ?? style.underline) ? {} : undefined,
					color: extra.color ?? style.color ?? INK
				})
			);
		};

		while ((match = pattern.exec(text)) !== null) {
			pushPlain(text.slice(last, match.index));
			const token = match[0];
			if (token.startsWith('`')) {
				pushPlain(token.slice(1, -1), { mono: true, color: '2A3550' });
			} else if (token.startsWith('$')) {
				pushPlain(token.slice(1, -1), { mono: true, color: '2A3550' });
			} else if (token.startsWith('***')) {
				output.push(...runs(token.slice(3, -3), { ...style, bold: true, italics: true }));
			} else if (token.startsWith('**')) {
				output.push(...runs(token.slice(2, -2), { ...style, bold: true }));
			} else if (token.startsWith('*')) {
				output.push(...runs(token.slice(1, -1), { ...style, italics: true }));
			} else {
				const link = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(token);
				if (link) {
					pushPlain(link[1], { underline: true, color: '1D4ED8' });
					if (link[2] && link[2] !== link[1]) pushPlain(` (${link[2]})`, { color: MUTED });
				} else {
					pushPlain(token);
				}
			}
			last = match.index + token.length;
		}
		pushPlain(text.slice(last));
		return output;
	};

	const children: Array<InstanceType<typeof Paragraph> | InstanceType<typeof Table>> = [];

	children.push(
		new Paragraph({
			children: runs(lesson.title, { bold: true }),
			heading: HeadingLevel.TITLE,
			spacing: { after: 120 }
		})
	);

	const metaLine = [
		meta.planTitle,
		`Lesson ${lesson.order}`,
		`${lesson.durationMinutes} min`,
		meta.language,
		meta.level
	]
		.filter(Boolean)
		.join('  ·  ');
	if (metaLine) {
		children.push(
			new Paragraph({
				children: [
					new TextRun({ text: metaLine, font: BODY_FONT, size: sizes.small, color: MUTED })
				],
				spacing: { after: 160 }
			})
		);
	}
	if (lesson.summary) {
		children.push(
			new Paragraph({
				children: runs(lesson.summary, { italics: true, color: MUTED }),
				spacing: { after: 240 }
			})
		);
	}

	if (lesson.objectives.length) {
		children.push(
			new Paragraph({
				children: [new TextRun({ text: 'Learning objectives', bold: true, size: sizes.h3 })],
				spacing: { before: 200, after: 100 }
			})
		);
		for (const objective of lesson.objectives) {
			children.push(
				new Paragraph({
					children: runs(objective),
					bullet: { level: 0 },
					spacing: { after: 60 }
				})
			);
		}
	}

	for (const block of parseBlocks(stripLeadingTitle(lesson.markdown, lesson.title))) {
		switch (block.kind) {
			case 'heading': {
				const level =
					block.level <= 1
						? HeadingLevel.HEADING_1
						: block.level === 2
							? HeadingLevel.HEADING_2
							: HeadingLevel.HEADING_3;
				children.push(
					new Paragraph({
						children: runs(block.text, { bold: true }),
						heading: level,
						spacing: { before: 260, after: 120 },
						border:
							block.level <= 2
								? { bottom: { style: BorderStyle.SINGLE, size: 4, color: RULE, space: 4 } }
								: undefined
					})
				);
				break;
			}
			case 'paragraph':
				children.push(
					new Paragraph({ children: runs(block.text), spacing: { after: 140 }, alignment: AlignmentType.LEFT })
				);
				break;
			case 'bullets':
				for (const item of block.items) {
					children.push(new Paragraph({ children: runs(item), bullet: { level: 0 }, spacing: { after: 60 } }));
				}
				break;
			case 'numbers':
				for (const item of block.items) {
					children.push(
						new Paragraph({ children: runs(item), numbering: { reference: 'lesson-steps', level: 0 }, spacing: { after: 60 } })
					);
				}
				break;
			case 'quote':
				children.push(
					new Paragraph({
						children: runs(block.text, { italics: true, color: MUTED }),
						indent: { left: 360 },
						border: { left: { style: BorderStyle.SINGLE, size: 12, color: '2A3550', space: 8 } },
						spacing: { before: 80, after: 160 }
					})
				);
				break;
			case 'table': {
				const cell = (text: string, header = false) =>
					new TableCell({
						children: [
							new Paragraph({
								children: runs(text, { bold: header, color: header ? INK : INK })
							})
						],
						shading: header
							? { type: ShadingType.CLEAR, fill: 'EEF2F7', color: 'auto' }
							: undefined,
						margins: { top: 60, bottom: 60, left: 90, right: 90 }
					});
				children.push(
					new Table({
						width: { size: 100, type: WidthType.PERCENTAGE },
						rows: [
							new TableRow({ children: block.header.map((text) => cell(text, true)), tableHeader: true }),
							...block.rows.map(
								(row) => new TableRow({ children: block.header.map((_, i) => cell(row[i] ?? '')) })
							)
						]
					})
				);
				children.push(new Paragraph({ children: [], spacing: { after: 160 } }));
				break;
			}
			case 'code':
				children.push(
					new Paragraph({
						children: block.text.split('\n').flatMap((line, lineIndex) => {
							const lineRuns = [
								new TextRun({ text: line, font: MONO_FONT, size: sizes.small, color: INK })
							];
							if (lineIndex < block.text.split('\n').length - 1) {
								lineRuns.push(new TextRun({ break: 1 }));
							}
							return lineRuns;
						}),
						shading: { type: ShadingType.CLEAR, fill: 'F3F5F9', color: 'auto' },
						border: { top: { style: BorderStyle.SINGLE, size: 4, color: RULE, space: 6 } },
						spacing: { before: 80, after: 160 }
					})
				);
				break;
			case 'math':
				children.push(
					new Paragraph({
						children: [new TextRun({ text: block.tex, font: MONO_FONT, size: 20, color: '2A3550' })],
						alignment: AlignmentType.CENTER,
						shading: { type: ShadingType.CLEAR, fill: 'F7F8FB', color: 'auto' },
						spacing: { before: 100, after: 160 }
					})
				);
				break;
			case 'hr':
				children.push(
					new Paragraph({
						children: [],
						border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: RULE, space: 1 } },
						spacing: { after: 200 }
					})
				);
				break;
			case 'image': {
				const image = await loadImage(block.src);
				if (!image) {
					children.push(
						new Paragraph({
							children: runs(`[Image: ${block.alt || 'illustration'}]`, {
								italics: true,
								color: MUTED
							}),
							spacing: { after: 140 }
						})
					);
					break;
				}
				const maxWidth = 440;
				const scale = Math.min(1, maxWidth / image.width);
				children.push(
					new Paragraph({
						children: [
							new ImageRun({
								type: image.type,
								data: image.data,
								transformation: {
									width: Math.round(image.width * scale),
									height: Math.round(image.height * scale)
								},
								altText: { name: block.alt || 'Lesson image', description: block.alt || '', title: block.alt || '' }
							})
						],
						alignment: AlignmentType.CENTER,
						spacing: { before: 120, after: 60 }
					})
				);
				if (block.caption || block.alt) {
					children.push(
						new Paragraph({
							children: runs(block.caption || block.alt, { italics: true, color: MUTED }),
							alignment: AlignmentType.CENTER,
							spacing: { after: 180 }
						})
					);
				}
				break;
			}
		}
	}

	const document = new Document({
		numbering: {
			config: [
				{
					reference: 'lesson-steps',
					levels: [
						{
							level: 0,
							format: 'decimal',
							text: '%1.',
							alignment: AlignmentType.START,
							style: { paragraph: { indent: { left: 720, hanging: 360 } } }
						}
					]
				}
			]
		},
		styles: {
			default: {
				document: {
					run: { font: BODY_FONT, size: sizes.body, color: INK },
					paragraph: { spacing: { line: 300 } }
				}
			}
		},
		sections: [
			{
				properties: {
					page: { margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 } }
				},
				children
			}
		]
	});

	const blob = await Packer.toBlob(document);
	saveBlob(blob, `${lessonFileStem(lesson)}.docx`);
}

/** Opens the dedicated print document; it calls window.print() itself. */
export function openLessonPrint(jobId: string, order: number) {
	const url = `/lesson/${encodeURIComponent(jobId)}/${order}/print?autoprint=1`;
	window.open(url, '_blank', 'noopener,noreferrer');
}
