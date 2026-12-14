<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { getStoredToken } from '#lib/auth';
	import { extractChapters, renderMarkdown, stripLeadingTitle } from '#lib/markdown';
	import { getPlannerJob, type Lesson, type PlannerJobDetail } from '#lib/planner';
	import '#lib/print.css';

	const jobId = $derived(page.params.jobId ?? '');
	const order = $derived(Number(page.params.order ?? 0));

	let detail = $state<PlannerJobDetail | null>(null);
	let error = $state('');
	let loading = $state(true);
	let printing = $state(false);

	const lesson = $derived<Lesson | null>(
		detail?.lessons.find((item) => item.order === order) ?? null
	);
	const bodyHtml = $derived(
		lesson ? renderMarkdown(stripLeadingTitle(lesson.markdown, lesson.title)) : ''
	);
	const chapters = $derived(lesson ? extractChapters(lesson.markdown) : []);

	async function imagesReady() {
		const images = Array.from(document.images);
		await Promise.all(
			images.map((image) =>
				image.complete
					? Promise.resolve()
					: new Promise<void>((resolve) => {
							image.addEventListener('load', () => resolve(), { once: true });
							image.addEventListener('error', () => resolve(), { once: true });
						})
			)
		);
	}

	async function printNow() {
		if (printing) return;
		try {
			printing = true;
			await document.fonts.ready.catch(() => undefined);
			await imagesReady();
			await new Promise((resolve) => setTimeout(resolve, 150));
			window.print();
		} finally {
			printing = false;
		}
	}

	onMount(async () => {
		if (!getStoredToken()) {
			goto('/login');
			return;
		}
		try {
			detail = await getPlannerJob(jobId);
			if (!detail?.lessons.some((item) => item.order === order)) {
				error = 'That lesson is not part of this study plan.';
			}
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not load this lesson';
		} finally {
			loading = false;
		}
		if (page.url.searchParams.get('autoprint') === '1' && !error) {
			await tick();
			await printNow();
		}
	});
</script>

<svelte:head>
	<title>Gurukul AI — {lesson?.title ?? 'Lesson'} (print)</title>
</svelte:head>

<div class="print-toolbar">
	<a href={`/lesson/${jobId}/${order}`}>← Back to lesson</a>
	<p>Formatted for A4. Choose “Save as PDF” in the print dialog.</p>
	<button type="button" onclick={printNow} disabled={printing || !lesson}>
		{printing ? 'Preparing…' : 'Print / Save as PDF'}
	</button>
</div>

<main class="print-doc">
	{#if loading}
		<p>Preparing the document…</p>
	{:else if error}
		<p>{error}</p>
		<p><a href={`/lesson/${jobId}/${order}`}>Back to lesson</a></p>
	{:else if lesson && detail}
		<header class="cover">
			<p class="kicker">{detail.syllabusTitle}</p>
			<h1>{lesson.title}</h1>
			<p class="subtitle">{lesson.summary}</p>
			<ul class="meta">
				<li>Lesson {lesson.order} of {detail.lessons.length}</li>
				<li>{lesson.durationMinutes} minutes</li>
				<li>{detail.job.options.language}</li>
				<li>{detail.job.options.level}</li>
			</ul>

			{#if lesson.objectives.length}
				<h2 class="cover-heading">Learning objectives</h2>
				<ol>
					{#each lesson.objectives as objective (objective)}
						<li>{objective}</li>
					{/each}
				</ol>
			{/if}

			{#if chapters.length}
				<h2 class="cover-heading">Contents</h2>
				<ol class="toc">
					{#each chapters as chapter (chapter.id)}
						<li>{chapter.title}</li>
					{/each}
				</ol>
			{/if}
		</header>

		<article class="wf-prose print-prose">
			{@html bodyHtml}
		</article>

		<footer class="doc-footer">
			<span>{detail.syllabusTitle}</span>
			<span>Lesson {lesson.order} · Gurukul AI</span>
		</footer>
	{/if}
</main>
