<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { authUser, getStoredToken } from '#lib/auth';
	import AppShell from '#lib/components/AppShell.svelte';
	import {
		formatDate,
		getDashboardSummary,
		type DashboardSummary,
		type PlannerJobSummary
	} from '#lib/planner';

	let summary = $state<DashboardSummary | null>(null);
	let error = $state('');
	let loading = $state(true);
	let timer: ReturnType<typeof setTimeout> | null = null;
	let alive = true;

	async function load() {
		try {
			summary = await getDashboardSummary();
			error = '';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not load your dashboard';
		} finally {
			loading = false;
		}
		schedule();
	}

	function schedule() {
		if (timer) clearTimeout(timer);
		if (!alive) return;
		const active = summary?.activeJob;
		if (active && (active.status === 'QUEUED' || active.status === 'PROCESSING')) {
			timer = setTimeout(load, 2500);
		}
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

	function jobHref(job: PlannerJobSummary): string {
		return job.status === 'COMPLETED' ? `/jobs/${job.id}` : `/jobs/${job.id}`;
	}

	function statusLabel(job: PlannerJobSummary): string {
		if (job.status === 'COMPLETED') return 'Ready';
		if (job.status === 'FAILED') return 'Failed';
		if (job.status === 'PROCESSING') return `${job.progressPercent}%`;
		return 'Queued';
	}
</script>

<svelte:head>
	<title>Gurukul AI — Home</title>
</svelte:head>

<AppShell active="home">
	<section class="welcome">
		<div>
			<p class="wf-eyebrow">Welcome back{$authUser?.full_name ? `, ${$authUser.full_name}` : ''}</p>
			<h1 class="wf-title">What do you want to learn today?</h1>
			<p class="wf-subtitle">
				Continue a lesson, practise a quiz, or turn your syllabus into a guided study plan.
			</p>
		</div>
		<a class="wf-btn wf-btn-primary" href="/new">Start a new lesson</a>
	</section>

	{#if error}
		<p class="wf-error">{error}</p>
	{/if}

	<section class="stats" aria-label="Learning stats">
		<div class="stat wf-card">
			<span class="stat-value">{summary?.stats.lessonsCompleted ?? 0}</span>
			<span class="stat-label">Lessons completed</span>
		</div>
		<div class="stat wf-card">
			<span class="stat-value">{summary?.stats.quizzesTaken ?? 0}</span>
			<span class="stat-label">Quizzes taken</span>
		</div>
		<div class="stat wf-card">
			<span class="stat-value">{summary?.stats.averageScore ?? 0}%</span>
			<span class="stat-label">Average score</span>
		</div>
		<div class="stat wf-card">
			<span class="stat-value">{summary?.stats.streakDays ?? 0}d</span>
			<span class="stat-label">Study streak</span>
		</div>
	</section>

	{#if summary?.continueLearning}
		<a
			class="continue wf-card"
			href={`/lesson/${summary.continueLearning.jobId}/${summary.continueLearning.lessonOrder}`}
		>
			<div class="continue-copy">
				<p class="wf-eyebrow">Continue learning</p>
				<h2 class="wf-section-title">Pick up lesson {summary.continueLearning.lessonOrder}</h2>
				<p class="wf-subtitle">
					You paused at {Math.floor(summary.continueLearning.positionSeconds / 60)} min. Jump back in and keep
					your streak going.
				</p>
			</div>
			<span class="continue-arrow" aria-hidden="true">→</span>
		</a>
	{/if}

	{#if summary?.activeJob}
		<div class="active wf-card">
			<div class="active-head">
				<div>
					<p class="wf-eyebrow">Building your plan</p>
					<h2 class="wf-section-title">{summary.activeJob.title}</h2>
					<p class="wf-small">{summary.activeJob.stageDetail || 'Getting started…'}</p>
				</div>
				<span class="wf-badge wf-badge-processing">{summary.activeJob.progressPercent}%</span>
			</div>
			<div class="wf-progress" aria-label="Plan progress">
				<div class="wf-progress-bar" style={`width: ${summary.activeJob.progressPercent}%`}></div>
			</div>
			<a class="active-link" href={`/jobs/${summary.activeJob.id}`}>View plan progress →</a>
		</div>
	{/if}

	<section class="section">
		<div class="section-head">
			<h2 class="wf-section-title">Your study plans</h2>
			<a class="wf-small" href="/library">Open library →</a>
		</div>

		{#if loading}
			<div class="wf-empty">Loading your plans…</div>
		{:else if !summary?.recentJobs.length}
			<div class="wf-empty">
				No plans yet. <a href="/new">Create your first lesson</a> from a topic or your syllabus.
			</div>
		{:else}
			<div class="jobs">
				{#each summary.recentJobs as job (job.id)}
					<a class="job wf-card" href={jobHref(job)}>
						<div class="job-top">
							<span class={`wf-badge wf-badge-${job.status.toLowerCase()}`}>{statusLabel(job)}</span>
							<span class="wf-small">{formatDate(job.createdAt)}</span>
						</div>
						<h3 class="job-title">{job.title}</h3>
						<p class="job-copy">{job.prompt}</p>
						<div class="job-meta">
							<span>{job.lessonCount} lessons</span>
							<span>{job.quizSetCount} quiz sets</span>
						</div>
						{#if job.status === 'PROCESSING' || job.status === 'QUEUED'}
							<div class="wf-progress">
								<div class="wf-progress-bar" style={`width: ${job.progressPercent}%`}></div>
							</div>
						{/if}
					</a>
				{/each}
			</div>
		{/if}
	</section>

	<section class="split">
		<div class="wf-card">
			<h2 class="wf-section-title">This week</h2>
			<p class="wf-small">A quick look at your learning rhythm.</p>
			<div class="week">
				{#each ['M', 'T', 'W', 'T', 'F', 'S', 'S'] as day, index (index)}
					<div class="week-day">
						<div class="week-bar" style={`height: ${12 + ((summary?.stats.minutesLearned ?? 0) + index * 9) % 42}px`}></div>
						<span>{day}</span>
					</div>
				{/each}
			</div>
			<p class="wf-small">{summary?.stats.minutesLearned ?? 0} minutes learned so far.</p>
		</div>

		<div class="wf-card">
			<h2 class="wf-section-title">Next study session</h2>
			{#if summary?.continueLearning}
				<p class="wf-subtitle">Continue lesson {summary.continueLearning.lessonOrder} for a focused 20 minutes.</p>
				<a class="wf-btn wf-btn-primary" href={`/lesson/${summary.continueLearning.jobId}/${summary.continueLearning.lessonOrder}`}>
					Resume lesson
				</a>
			{:else}
				<p class="wf-subtitle">Pick a topic from your syllabus and let your AI teacher build the first lesson.</p>
				<a class="wf-btn wf-btn-primary" href="/new">Plan a lesson</a>
			{/if}
		</div>
	</section>
</AppShell>

<style>
	.welcome {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 20px;
		margin-bottom: 24px;
		flex-wrap: wrap;
	}
	.welcome .wf-subtitle {
		margin-top: 8px;
		max-width: 620px;
	}
	.stats {
		display: grid;
		grid-template-columns: repeat(4, minmax(0, 1fr));
		gap: 14px;
		margin-bottom: 20px;
	}
	.stat {
		padding: 18px 20px;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.stat-value {
		font-size: 28px;
		font-weight: 700;
		letter-spacing: -0.8px;
		color: var(--text);
	}
	.stat-label {
		font-size: 12px;
		font-weight: 600;
		color: var(--text-subtle);
	}
	.continue {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 20px;
		text-decoration: none;
		margin-bottom: 20px;
		background: linear-gradient(120deg, var(--accent-soft), var(--bg-surface) 70%);
	}
	.continue .wf-subtitle {
		margin-top: 6px;
	}
	.continue-arrow {
		font-size: 28px;
		color: var(--accent);
	}
	.active {
		margin-bottom: 20px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.active-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 16px;
	}
	.active-link {
		font-size: 13px;
		font-weight: 600;
		color: var(--text-muted);
	}
	.section {
		margin-bottom: 24px;
	}
	.section-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 12px;
	}
	.jobs {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
		gap: 14px;
	}
	.job {
		display: flex;
		flex-direction: column;
		gap: 8px;
		text-decoration: none;
		transition: transform 0.15s ease, filter 0.15s ease;
	}
	.job:hover {
		transform: translateY(-2px);
		filter: brightness(1.02);
	}
	.job-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
	}
	.job-title {
		font-size: 16px;
		font-weight: 700;
		color: var(--text);
		letter-spacing: -0.2px;
	}
	.job-copy {
		font-size: 13px;
		line-height: 20px;
		color: var(--text-muted);
		display: -webkit-box;
		-webkit-line-clamp: 2;
		line-clamp: 2;
		-webkit-box-orient: vertical;
		overflow: hidden;
	}
	.job-meta {
		display: flex;
		gap: 14px;
		font-size: 12px;
		font-weight: 600;
		color: var(--text-subtle);
		margin-top: auto;
	}
	.split {
		display: grid;
		grid-template-columns: 1.2fr 1fr;
		gap: 14px;
	}
	.split .wf-btn {
		margin-top: 14px;
	}
	.week {
		display: flex;
		align-items: flex-end;
		gap: 14px;
		height: 90px;
		margin: 18px 0 8px;
	}
	.week-day {
		flex: 1;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 6px;
		height: 100%;
		justify-content: flex-end;
		font-size: 11px;
		font-weight: 600;
		color: var(--text-subtle);
	}
	.week-bar {
		width: 100%;
		max-width: 28px;
		border-radius: 8px 8px 4px 4px;
		background: var(--accent-soft);
		border: 1px solid var(--border);
	}
	@media (max-width: 900px) {
		.stats {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
		.split {
			grid-template-columns: 1fr;
		}
	}
</style>
