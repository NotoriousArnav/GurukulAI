<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getStoredToken } from '#lib/auth';
	import AppShell from '#lib/components/AppShell.svelte';
	import {
		formatDate,
		formatMinutes,
		getDashboardSummary,
		getPlannerJob,
		listPlannerJobs,
		listQuizAttempts,
		type DashboardSummary,
		type Lesson,
		type PlannerJobDetail,
		type PlannerJobSummary,
		type QuizAttempt
	} from '#lib/planner';

	type PlanRow = {
		job: PlannerJobSummary;
		lessons: Lesson[];
		completed: number;
		percent: number;
	};

	let summary = $state<DashboardSummary | null>(null);
	let attempts = $state<QuizAttempt[]>([]);
	let plans = $state<PlanRow[]>([]);
	let loading = $state(true);
	let error = $state('');

	const days = $derived.by(() => {
		const labels = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
		const buckets: { label: string; date: string; count: number; score: number }[] = [];
		for (let offset = 6; offset >= 0; offset -= 1) {
			const date = new Date();
			date.setDate(date.getDate() - offset);
			buckets.push({
				label: labels[date.getDay()],
				date: date.toISOString().slice(0, 10),
				count: 0,
				score: 0
			});
		}
		for (const attempt of attempts) {
			const key = attempt.createdAt.slice(0, 10);
			const bucket = buckets.find((item) => item.date === key);
			if (bucket) {
				bucket.count += 1;
				bucket.score += attempt.total ? attempt.score / attempt.total : 0;
			}
		}
		const peak = Math.max(1, ...buckets.map((bucket) => bucket.count));
		return buckets.map((bucket) => ({
			...bucket,
			height: bucket.count ? 22 + (bucket.count / peak) * 62 : 8
		}));
	});

	function planTitle(jobId: string): string {
		return plans.find((plan) => plan.job.id === jobId)?.job.title ?? 'Study plan';
	}

	function lessonTitle(jobId: string, order: number): string {
		const plan = plans.find((row) => row.job.id === jobId);
		return plan?.lessons.find((lesson) => lesson.order === order)?.title ?? `Lesson ${order}`;
	}

	function percent(attempt: QuizAttempt): number {
		return attempt.total ? Math.round((attempt.score / attempt.total) * 100) : 0;
	}

	async function load() {
		try {
			const [dashboard, jobs, attemptList] = await Promise.all([
				getDashboardSummary(),
				listPlannerJobs(),
				listQuizAttempts()
			]);
			summary = dashboard;
			attempts = attemptList;

			const ready = jobs.filter((job) => job.status === 'COMPLETED').slice(0, 8);
			const details = await Promise.all(ready.map((job) => getPlannerJob(job.id)));
			plans = details
				.filter((detail): detail is PlannerJobDetail => !!detail)
				.map((detail) => {
					const completed = detail.lessons.filter(
						(lesson) => lesson.progress?.status === 'COMPLETED'
					).length;
					return {
						job: detail.job,
						lessons: detail.lessons,
						completed,
						percent: detail.lessons.length
							? Math.round((completed / detail.lessons.length) * 100)
							: 0
					};
				});
			error = '';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not load your progress';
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
	<title>Gurukul AI — Progress &amp; Reports</title>
</svelte:head>

<AppShell active="progress">
	<header class="head">
		<div>
			<p class="wf-eyebrow">Progress &amp; reports</p>
			<h1 class="wf-title">See how far you have come</h1>
			<p class="wf-subtitle">
				Quiz scores, study time, and plan completion in one place — so you know exactly what to revise next.
			</p>
		</div>
		<a class="wf-btn wf-btn-primary" href="/new">Start a new lesson</a>
	</header>

	{#if error}
		<p class="wf-error">{error}</p>
	{/if}

	{#if loading}
		<div class="wf-empty">Gathering your reports…</div>
	{:else}
		<section class="stats" aria-label="Learning summary">
			<div class="wf-card stat">
				<span class="stat-value">{summary?.stats.lessonsCompleted ?? 0}</span>
				<span class="stat-label">Lessons completed</span>
			</div>
			<div class="wf-card stat">
				<span class="stat-value">{summary?.stats.quizzesTaken ?? 0}</span>
				<span class="stat-label">Quizzes taken</span>
			</div>
			<div class="wf-card stat">
				<span class="stat-value">{summary?.stats.averageScore ?? 0}%</span>
				<span class="stat-label">Average score</span>
			</div>
			<div class="wf-card stat">
				<span class="stat-value">{formatMinutes((summary?.stats.minutesLearned ?? 0) * 60)}</span>
				<span class="stat-label">Time learned</span>
			</div>
			<div class="wf-card stat">
				<span class="stat-value">{summary?.stats.streakDays ?? 0}d</span>
				<span class="stat-label">Study streak</span>
			</div>
		</section>

		<div class="split">
			<section class="wf-card">
				<div class="card-head">
					<div>
						<h2 class="wf-section-title">This week</h2>
						<p class="wf-small">Quiz attempts over the last seven days.</p>
					</div>
					<span class="wf-chip">{attempts.length} total attempts</span>
				</div>
				<div class="week" aria-hidden="true">
					{#each days as day (day.date)}
						<div class="week-day">
							<span class="week-bar" style={`height: ${day.height}px`}>
								{#if day.count}
									<span class="week-count">{day.count}</span>
								{/if}
							</span>
							<span class="week-label">{day.label}</span>
						</div>
					{/each}
				</div>
			</section>

			<section class="wf-card">
				<div class="card-head">
					<div>
						<h2 class="wf-section-title">Readiness</h2>
						<p class="wf-small">Average plan completion across your library.</p>
					</div>
				</div>
				{#if plans.length}
					{@const readiness = Math.round(
						plans.reduce((total, plan) => total + plan.percent, 0) / plans.length
					)}
					<div class="readiness">
						<span class="readiness-value">{readiness}%</span>
						<div class="wf-progress">
							<div class="wf-progress-bar" style={`width: ${readiness}%`}></div>
						</div>
					</div>
					<a class="wf-btn wf-btn-ghost readiness-link" href="/path">Open learning path →</a>
				{:else}
					<p class="wf-small">Finish a study plan to see your exam readiness build up.</p>
					<a class="wf-btn wf-btn-ghost readiness-link" href="/new">Create a plan</a>
				{/if}
			</section>
		</div>

		<section class="section">
			<div class="card-head">
				<h2 class="wf-section-title">Plan completion</h2>
				<a class="wf-small" href="/library">View all plans →</a>
			</div>
			{#if !plans.length}
				<div class="wf-empty">No study plans yet. <a href="/new">Create your first lesson</a>.</div>
			{:else}
				<div class="plans">
					{#each plans as plan (plan.job.id)}
						<a class="wf-card plan" href={`/jobs/${plan.job.id}`}>
							<div class="plan-head">
								<div class="plan-copy">
									<h3 class="plan-title">{plan.job.title}</h3>
									<p class="wf-small">
										{plan.completed} of {plan.lessons.length} lessons · updated {formatDate(plan.job.updatedAt ?? plan.job.createdAt)}
									</p>
								</div>
								<span class="plan-percent">{plan.percent}%</span>
							</div>
							<div class="wf-progress">
								<div class="wf-progress-bar" style={`width: ${plan.percent}%`}></div>
							</div>
						</a>
					{/each}
				</div>
			{/if}
		</section>

		<section class="section">
			<div class="card-head">
				<h2 class="wf-section-title">Quiz history</h2>
				<span class="wf-small">{attempts.length} attempts</span>
			</div>
			{#if !attempts.length}
				<div class="wf-empty">
					No quiz attempts yet. Open a lesson and take a quick check to start tracking scores.
				</div>
			{:else}
				<div class="wf-card table-wrap">
					<table class="table">
						<thead>
							<tr>
								<th scope="col">Date</th>
								<th scope="col">Plan</th>
								<th scope="col">Lesson</th>
								<th scope="col">Set</th>
								<th scope="col">Score</th>
								<th scope="col"></th>
							</tr>
						</thead>
						<tbody>
							{#each attempts as attempt (attempt.id)}
								<tr>
									<td>{formatDate(attempt.createdAt)}</td>
									<td class="truncate">{planTitle(attempt.jobId)}</td>
									<td class="truncate">{lessonTitle(attempt.jobId, attempt.lessonOrder)}</td>
									<td>Set {attempt.setNumber}</td>
									<td>
										<span class="score" class:is-low={percent(attempt) < 50}>
											{attempt.score}/{attempt.total} · {percent(attempt)}%
										</span>
									</td>
									<td class="row-action">
										<a class="wf-small" href={`/lesson/${attempt.jobId}/${attempt.lessonOrder}`}>Review →</a>
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		</section>
	{/if}
</AppShell>

<style>
	.head {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 20px;
		margin-bottom: 24px;
		flex-wrap: wrap;
	}
	.head .wf-subtitle {
		margin-top: 8px;
		max-width: 640px;
	}
	.stats {
		display: grid;
		grid-template-columns: repeat(5, minmax(0, 1fr));
		gap: 12px;
		margin-bottom: 18px;
	}
	.stat {
		padding: 16px 18px;
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.stat-value {
		font-size: 26px;
		font-weight: 700;
		letter-spacing: -0.8px;
	}
	.stat-label {
		font-size: 12px;
		font-weight: 600;
		color: var(--text-subtle);
	}
	.split {
		display: grid;
		grid-template-columns: 1.5fr 1fr;
		gap: 14px;
		margin-bottom: 22px;
	}
	.card-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 12px;
		margin-bottom: 12px;
	}
	.week {
		display: flex;
		align-items: flex-end;
		gap: 12px;
		height: 110px;
	}
	.week-day {
		flex: 1;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: flex-end;
		gap: 6px;
		height: 100%;
	}
	.week-bar {
		width: 100%;
		max-width: 34px;
		border-radius: 8px 8px 4px 4px;
		background: var(--accent-soft);
		border: 1px solid var(--border);
		display: flex;
		align-items: flex-start;
		justify-content: center;
		padding-top: 3px;
	}
	.week-count {
		font-size: 10px;
		font-weight: 700;
		color: var(--text-muted);
	}
	.week-label {
		font-size: 11px;
		font-weight: 600;
		color: var(--text-subtle);
	}
	.readiness {
		display: flex;
		flex-direction: column;
		gap: 10px;
		margin: 8px 0 14px;
	}
	.readiness-value {
		font-size: 36px;
		font-weight: 700;
		letter-spacing: -1.2px;
	}
	.readiness-link {
		align-self: flex-start;
	}
	.section {
		margin-bottom: 26px;
	}
	.plans {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
		gap: 12px;
	}
	.plan {
		text-decoration: none;
		display: flex;
		flex-direction: column;
		gap: 10px;
		transition: transform 0.15s ease;
	}
	.plan:hover {
		transform: translateY(-1px);
	}
	.plan-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 12px;
	}
	.plan-copy {
		min-width: 0;
	}
	.plan-title {
		font-size: 15px;
		font-weight: 700;
		letter-spacing: -0.2px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.plan-percent {
		font-size: 18px;
		font-weight: 700;
	}
	.table-wrap {
		padding: 6px 4px;
		overflow-x: auto;
	}
	.table {
		width: 100%;
		border-collapse: collapse;
		font-size: 13px;
	}
	.table th {
		text-align: left;
		font-size: 11px;
		font-weight: 700;
		letter-spacing: 0.4px;
		text-transform: uppercase;
		color: var(--text-subtle);
		padding: 10px 14px;
		border-bottom: 1px solid var(--border);
		white-space: nowrap;
	}
	.table td {
		padding: 11px 14px;
		border-bottom: 1px solid var(--border);
		color: var(--text-muted);
		vertical-align: middle;
	}
	.table tbody tr:last-child td {
		border-bottom: 0;
	}
	.table tbody tr:hover td {
		background: var(--bg-surface-2);
	}
	.truncate {
		max-width: 230px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.score {
		font-weight: 700;
		color: var(--text);
	}
	.score.is-low {
		color: var(--danger);
	}
	.row-action {
		text-align: right;
		white-space: nowrap;
	}
	@media (max-width: 1080px) {
		.stats {
			grid-template-columns: repeat(3, minmax(0, 1fr));
		}
		.split {
			grid-template-columns: 1fr;
		}
	}
	@media (max-width: 640px) {
		.stats {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
</style>
