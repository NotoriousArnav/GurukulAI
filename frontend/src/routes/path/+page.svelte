<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getStoredToken } from '#lib/auth';
	import AppShell from '#lib/components/AppShell.svelte';
	import {
		getPlannerJob,
		listPlannerJobs,
		type Lesson,
		type PlannerJobDetail,
		type PlannerJobSummary
	} from '#lib/planner';

	type Unit = {
		job: PlannerJobSummary;
		lessons: Lesson[];
		mastery: number;
	};

	let units = $state<Unit[]>([]);
	let loading = $state(true);
	let error = $state('');

	function lessonMastery(lesson: Lesson): number {
		if (lesson.bestScore != null) return lesson.bestScore;
		if (lesson.progress?.status === 'COMPLETED') return 100;
		if (lesson.progress?.status === 'IN_PROGRESS') return 40;
		return 0;
	}

	function unitMastery(lessons: Lesson[]): number {
		if (!lessons.length) return 0;
		return Math.round(lessons.reduce((total, lesson) => total + lessonMastery(lesson), 0) / lessons.length);
	}

	const readiness = $derived(
		units.length ? Math.round(units.reduce((total, unit) => total + unit.mastery, 0) / units.length) : 0
	);

	async function load() {
		try {
			const jobs = await listPlannerJobs();
			const ready = jobs.filter((job) => job.status === 'COMPLETED').slice(0, 6);
			const details = await Promise.all(ready.map((job) => getPlannerJob(job.id)));
			units = details
				.filter((detail): detail is PlannerJobDetail => !!detail)
				.map((detail) => ({
					job: detail.job,
					lessons: detail.lessons,
					mastery: unitMastery(detail.lessons)
				}));
			error = '';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not build your learning path';
		} finally {
			loading = false;
		}
	}

	onMount(() => {
		if (!getStoredToken()) {
			goto('/login');
			return;
		}
		load();
	});
</script>

<svelte:head>
	<title>Gurukul AI — Learning Path</title>
</svelte:head>

<AppShell active="path">
	<header class="head">
		<div>
			<p class="wf-eyebrow">Learning path</p>
			<h1 class="wf-title">Your route from first lesson to exam ready</h1>
			<p class="wf-subtitle">Units follow the plans you generated. Mastery grows as you finish lessons and quizzes.</p>
		</div>
		<div class="readiness wf-card">
			<span class="readiness-value">{readiness}%</span>
			<span class="wf-small">Exam readiness</span>
			<div class="wf-progress">
				<div class="wf-progress-bar" style={`width: ${readiness}%`}></div>
			</div>
		</div>
	</header>

	{#if error}
		<p class="wf-error">{error}</p>
	{/if}

	{#if loading}
		<div class="wf-empty">Building your path…</div>
	{:else if !units.length}
		<div class="wf-empty">
			Your path starts with a study plan. <a href="/new">Create a lesson</a> from a topic or your syllabus.
		</div>
	{:else}
		<ol class="units">
			{#each units as unit, index (unit.job.id)}
				<li class="unit">
					<div class="unit-rail">
						<span class="unit-dot">{index + 1}</span>
						{#if index < units.length - 1}<span class="unit-line"></span>{/if}
					</div>
					<div class="wf-card unit-card">
						<div class="unit-head">
							<div>
								<p class="wf-eyebrow">Unit {index + 1}</p>
								<h2 class="wf-section-title">{unit.job.title}</h2>
								<p class="wf-small">{unit.lessons.length} lessons · {unit.job.quizSetCount} quiz sets</p>
							</div>
							<div class="mastery">
								<span class="mastery-value">{unit.mastery}%</span>
								<span class="wf-small">Mastery</span>
							</div>
						</div>

						<div class="wf-progress">
							<div class="wf-progress-bar" style={`width: ${unit.mastery}%`}></div>
						</div>

						<ul class="lessons">
							{#each unit.lessons as lesson (lesson.order)}
								<li>
									<a href={`/lesson/${unit.job.id}/${lesson.order}`}>
										<span class="lesson-state" class:is-done={lesson.progress?.status === 'COMPLETED'}>
											{lesson.progress?.status === 'COMPLETED' ? '✓' : lesson.order}
										</span>
										<span class="lesson-copy">
											<span class="lesson-title">{lesson.title}</span>
											<span class="wf-small">
												{lesson.bestScore != null ? `Best quiz ${lesson.bestScore}%` : 'No quiz attempts yet'}
											</span>
										</span>
										<span class="lesson-go" aria-hidden="true">→</span>
									</a>
								</li>
							{/each}
						</ul>
					</div>
				</li>
			{/each}
		</ol>
	{/if}
</AppShell>

<style>
	.head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 20px;
		margin-bottom: 26px;
		flex-wrap: wrap;
	}
	.head .wf-subtitle {
		margin-top: 8px;
		max-width: 640px;
	}
	.readiness {
		min-width: 210px;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.readiness-value {
		font-size: 34px;
		font-weight: 700;
		letter-spacing: -1px;
	}
	.units {
		list-style: none;
		padding: 0;
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.unit {
		display: grid;
		grid-template-columns: 42px minmax(0, 1fr);
		gap: 12px;
	}
	.unit-rail {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 6px;
	}
	.unit-dot {
		width: 34px;
		height: 34px;
		border-radius: 9999px;
		background: var(--accent);
		color: var(--accent-contrast);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 13px;
		font-weight: 700;
		flex-shrink: 0;
	}
	.unit-line {
		flex: 1;
		width: 2px;
		background: var(--border);
		border-radius: 2px;
	}
	.unit-card {
		margin-bottom: 18px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.unit-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 16px;
	}
	.mastery {
		text-align: right;
		display: flex;
		flex-direction: column;
	}
	.mastery-value {
		font-size: 24px;
		font-weight: 700;
		letter-spacing: -0.6px;
	}
	.lessons {
		list-style: none;
		padding: 0;
		margin: 4px 0 0;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.lessons a {
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 9px 10px;
		border-radius: 12px;
		text-decoration: none;
	}
	.lessons a:hover {
		background: var(--bg-surface-2);
	}
	.lesson-state {
		width: 28px;
		height: 28px;
		border-radius: 9999px;
		border: 1px solid var(--border);
		background: var(--bg-surface-2);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 12px;
		font-weight: 700;
		flex-shrink: 0;
	}
	.lesson-state.is-done {
		background: var(--accent-soft);
		border-color: var(--accent);
	}
	.lesson-copy {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
	}
	.lesson-title {
		font-size: 14px;
		font-weight: 600;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.lesson-go {
		color: var(--text-subtle);
	}
</style>
