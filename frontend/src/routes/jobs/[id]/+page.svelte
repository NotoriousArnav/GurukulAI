<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { getStoredToken } from '#lib/auth';
	import AppShell from '#lib/components/AppShell.svelte';
	import { getPlannerJob, type PlannerJobDetail } from '#lib/planner';

	const jobId = $derived(page.params.id ?? '');

	let detail = $state<PlannerJobDetail | null>(null);
	let error = $state('');
	let loading = $state(true);
	let timer: ReturnType<typeof setTimeout> | null = null;
	let alive = true;

	async function load() {
		try {
			detail = await getPlannerJob(jobId);
			error = detail ? '' : 'This study plan could not be found.';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not load this study plan';
		} finally {
			loading = false;
		}
		schedule();
	}

	function schedule() {
		if (timer) clearTimeout(timer);
		const status = detail?.job.status;
		if (!alive || (status !== 'QUEUED' && status !== 'PROCESSING')) return;
		timer = setTimeout(load, 2500);
	}

	onMount(() => {
		if (!getStoredToken()) {
			goto('/login');
			return;
		}
		load();
		return () => {
			alive = false;
			if (timer) clearTimeout(timer);
		};
	});

	const stages = [
		{ key: 'queued', label: 'Queued' },
		{ key: 'loading_materials', label: 'Reading materials' },
		{ key: 'building_syllabus', label: 'Designing syllabus' },
		{ key: 'generating_lesson', label: 'Writing lessons' },
		{ key: 'generating_images', label: 'Adding illustrations' },
		{ key: 'generating_quizzes', label: 'Building quizzes' },
		{ key: 'done', label: 'Ready' }
	];

	function stageIndex(stage: string): number {
		if (stage === 'starting' || stage === 'queued_retry') return 0;
		const index = stages.findIndex((item) => item.key === stage);
		return index < 0 ? 0 : index;
	}
</script>

<svelte:head>
	<title>Gurukul AI — Study plan</title>
</svelte:head>

<AppShell active="home">
	{#if loading}
		<div class="wf-empty">Loading your study plan…</div>
	{:else if error}
		<p class="wf-error">{error}</p>
		<a class="wf-btn wf-btn-ghost" href="/new">Create a new lesson</a>
	{:else if detail}
		<header class="head">
			<div>
				<p class="wf-eyebrow">Study plan</p>
				<h1 class="wf-title">{detail.job.title}</h1>
				<p class="wf-subtitle">{detail.syllabusOverview || detail.job.prompt}</p>
			</div>
			<span class={`wf-badge wf-badge-${detail.job.status.toLowerCase()}`}>
				{detail.job.status === 'COMPLETED'
					? 'Ready'
					: detail.job.status === 'FAILED'
						? 'Failed'
						: `${detail.job.progressPercent}%`}
			</span>
		</header>

		{#if detail.job.status === 'QUEUED' || detail.job.status === 'PROCESSING'}
			<section class="wf-card progress-card">
				<div class="progress-head">
					<div>
						<h2 class="wf-section-title">Your AI teacher is building this plan</h2>
						<p class="wf-small">{detail.job.stageDetail || 'Getting started…'}</p>
					</div>
					<span class="progress-value">{detail.job.progressPercent}%</span>
				</div>
				<div class="wf-progress">
					<div class="wf-progress-bar" style={`width: ${detail.job.progressPercent}%`}></div>
				</div>
				<ol class="timeline">
					{#each stages as stage, index (stage.key)}
						<li
							class:is-done={stageIndex(detail.job.stage) > index}
							class:is-current={stageIndex(detail.job.stage) === index}
						>
							<span class="dot"></span>
							<span>{stage.label}</span>
						</li>
					{/each}
				</ol>
				<p class="wf-small">This page refreshes automatically every few seconds.</p>
			</section>
		{:else if detail.job.status === 'FAILED'}
			<section class="wf-card failed">
				<h2 class="wf-section-title">This plan could not be completed</h2>
				<p class="wf-error">{detail.job.error || 'The planner stopped before finishing.'}</p>
				<a class="wf-btn wf-btn-primary" href="/new">Try again</a>
			</section>
		{:else}
			<section class="plan-head">
				<div class="plan-meta">
					<span class="wf-chip">{detail.lessons.length} lessons</span>
					<span class="wf-chip">{detail.totalMinutes} min total</span>
					<span class="wf-chip">{detail.job.options.level}</span>
					<span class="wf-chip">{detail.job.options.language}</span>
				</div>
				{#if detail.lessons.length}
					<a class="wf-btn wf-btn-primary" href={`/lesson/${detail.job.id}/${detail.lessons[0].order}`}>
						Start lesson 1
					</a>
				{/if}
			</section>

			<section class="lessons">
				{#each detail.lessons as lesson (lesson.order)}
					<a class="lesson wf-card" href={`/lesson/${detail.job.id}/${lesson.order}`}>
						<div class="lesson-top">
							<span class="lesson-number">{lesson.order}</span>
							<div class="lesson-meta">
								<span class="wf-small">{lesson.durationMinutes} min</span>
								{#if lesson.bestScore != null}
									<span class="wf-chip">Best {lesson.bestScore}%</span>
								{/if}
							</div>
						</div>
						<h3 class="lesson-title">{lesson.title}</h3>
						<p class="lesson-copy">{lesson.summary}</p>
						{#if lesson.objectives.length}
							<ul class="objectives">
								{#each lesson.objectives.slice(0, 3) as objective (objective)}
									<li>{objective}</li>
								{/each}
							</ul>
						{/if}
						<span class="lesson-foot">
							{lesson.quizSets.length} quiz sets · {lesson.progress?.status === 'COMPLETED'
								? 'Completed'
								: lesson.progress?.status === 'IN_PROGRESS'
									? 'In progress'
									: 'Not started'}
						</span>
					</a>
				{/each}
			</section>
		{/if}
	{/if}
</AppShell>

<style>
	.head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 20px;
		margin-bottom: 24px;
		flex-wrap: wrap;
	}
	.head .wf-subtitle {
		margin-top: 8px;
		max-width: 720px;
	}
	.progress-card {
		display: flex;
		flex-direction: column;
		gap: 14px;
		max-width: 760px;
	}
	.progress-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 16px;
	}
	.progress-value {
		font-size: 26px;
		font-weight: 700;
		letter-spacing: -0.8px;
	}
	.timeline {
		list-style: none;
		padding: 0;
		margin: 4px 0;
		display: flex;
		flex-wrap: wrap;
		gap: 8px 18px;
	}
	.timeline li {
		display: flex;
		align-items: center;
		gap: 7px;
		font-size: 12px;
		font-weight: 600;
		color: var(--text-subtle);
	}
	.timeline .dot {
		width: 8px;
		height: 8px;
		border-radius: 9999px;
		background: var(--border-strong);
	}
	.timeline li.is-done {
		color: var(--text-muted);
	}
	.timeline li.is-done .dot {
		background: var(--text-muted);
	}
	.timeline li.is-current {
		color: var(--text);
	}
	.timeline li.is-current .dot {
		background: var(--accent);
		box-shadow: 0 0 0 4px var(--focus-ring);
	}
	.failed {
		display: flex;
		flex-direction: column;
		gap: 14px;
		align-items: flex-start;
		max-width: 720px;
	}
	.plan-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		margin-bottom: 18px;
		flex-wrap: wrap;
	}
	.plan-meta {
		display: flex;
		gap: 8px;
		flex-wrap: wrap;
	}
	.lessons {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
		gap: 14px;
	}
	.lesson {
		display: flex;
		flex-direction: column;
		gap: 10px;
		text-decoration: none;
		transition: transform 0.15s ease, filter 0.15s ease;
	}
	.lesson:hover {
		transform: translateY(-2px);
		filter: brightness(1.02);
	}
	.lesson-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
	}
	.lesson-number {
		width: 30px;
		height: 30px;
		border-radius: 9999px;
		background: var(--accent-soft);
		border: 1px solid var(--border);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 13px;
		font-weight: 700;
	}
	.lesson-meta {
		display: flex;
		align-items: center;
		gap: 8px;
	}
	.lesson-title {
		font-size: 17px;
		font-weight: 700;
		letter-spacing: -0.2px;
	}
	.lesson-copy {
		font-size: 13px;
		line-height: 21px;
		color: var(--text-muted);
	}
	.objectives {
		margin: 0;
		padding-left: 18px;
		font-size: 12px;
		line-height: 20px;
		color: var(--text-subtle);
	}
	.lesson-foot {
		margin-top: auto;
		font-size: 12px;
		font-weight: 600;
		color: var(--text-subtle);
	}
</style>
