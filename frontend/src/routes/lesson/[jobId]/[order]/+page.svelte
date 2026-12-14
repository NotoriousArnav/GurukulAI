<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { getStoredToken } from '#lib/auth';
	import AppShell from '#lib/components/AppShell.svelte';
	import { downloadLessonDocx, downloadLessonMarkdown, openLessonPrint } from '#lib/export';
	import { extractChapters, renderInlineMarkdown, renderMarkdown, stripLeadingTitle } from '#lib/markdown';
	import {
		getPlannerJob,
		submitQuizAttempt,
		updateLessonProgress,
		type Lesson,
		type PlannerJobDetail,
		type QuizAttempt,
		type QuizSet
	} from '#lib/planner';

	const jobId = $derived(page.params.jobId ?? '');
	const order = $derived(Number(page.params.order ?? 0));

	type LessonTab = 'notes' | 'podcast' | 'video';
	const tabs: Array<{ id: LessonTab; label: string }> = [
		{ id: 'notes', label: 'Lesson' },
		{ id: 'podcast', label: 'Podcast' },
		{ id: 'video', label: 'Video' }
	];
	const waveBars = Array.from({ length: 56 }, (_, index) => 18 + ((index * 37) % 64));

	function parseTab(value: string | null): LessonTab {
		return value === 'podcast' || value === 'video' ? value : 'notes';
	}

	const activeTab = $derived(parseTab(page.url.searchParams.get('tab')));

	async function selectTab(tab: LessonTab) {
		if (tab === activeTab) return;
		await goto(`?tab=${tab}`, { replace: true, reset: false });
	}

	function onTabKeydown(event: KeyboardEvent) {
		const index = tabs.findIndex((tab) => tab.id === activeTab);
		if (index < 0) return;
		let next = -1;
		if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
		else if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
		else if (event.key === 'Home') next = 0;
		else if (event.key === 'End') next = tabs.length - 1;
		if (next < 0) return;
		event.preventDefault();
		const target = tabs[next];
		void selectTab(target.id).then(() => document.getElementById(`tab-${target.id}`)?.focus());
	}

	let detail = $state<PlannerJobDetail | null>(null);
	let error = $state('');
	let loading = $state(true);
	let startedAt = Date.now();
	let completed = $state(false);

	const lesson = $derived<Lesson | null>(
		detail?.lessons.find((item) => item.order === order) ?? null
	);
	const bodyHtml = $derived(
		lesson ? renderMarkdown(stripLeadingTitle(lesson.markdown, lesson.title)) : ''
	);
	const chapters = $derived(lesson ? extractChapters(lesson.markdown) : []);

	let quizOpen = $state(false);
	let quizSet = $state<QuizSet | null>(null);
	let answers = $state<number[]>([]);
	let questionIndex = $state(0);
	let submitting = $state(false);
	let attempt = $state<QuizAttempt | null>(null);
	let quizError = $state('');

	let downloadOpen = $state(false);
	let exporting = $state(false);

	function onWindowClick(event: MouseEvent) {
		if (!downloadOpen) return;
		const target = event.target as HTMLElement | null;
		if (!target?.closest('.download')) downloadOpen = false;
	}

	function onWindowKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape' && downloadOpen) downloadOpen = false;
	}

	function saveMarkdown() {
		if (!lesson) return;
		downloadOpen = false;
		downloadLessonMarkdown(lesson);
	}

	async function saveDocx() {
		if (!lesson || exporting) return;
		downloadOpen = false;
		exporting = true;
		try {
			await downloadLessonDocx(lesson, {
				planTitle: detail?.syllabusTitle,
				language: detail?.job.options.language,
				level: detail?.job.options.level
			});
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not build the DOCX file';
		} finally {
			exporting = false;
		}
	}

	function savePdf() {
		downloadOpen = false;
		openLessonPrint(jobId, order);
	}

	async function load() {
		try {
			detail = await getPlannerJob(jobId);
			if (!detail) {
				error = 'This study plan could not be found.';
				return;
			}
			const target = detail.lessons.find((item) => item.order === order);
			if (!target) {
				error = 'That lesson is not part of this study plan.';
				return;
			}
			completed = target.progress?.status === 'COMPLETED';
			if (!completed) {
				await updateLessonProgress(jobId, order, 'IN_PROGRESS', 0, 0);
			}
			error = '';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not load this lesson';
		} finally {
			loading = false;
		}
	}

	function elapsedSeconds(): number {
		return Math.max(0, Math.round((Date.now() - startedAt) / 1000));
	}

	async function markComplete() {
		try {
			await updateLessonProgress(jobId, order, 'COMPLETED', elapsedSeconds(), 0);
			completed = true;
			if (detail && lesson) {
				detail = {
					...detail,
					lessons: detail.lessons.map((item) =>
						item.order === order
							? {
									...item,
									progress: {
										jobId,
										lessonOrder: order,
										status: 'COMPLETED',
										timeSpentSeconds: elapsedSeconds(),
										positionSeconds: 0,
										updatedAt: new Date().toISOString()
									}
								}
							: item
					)
				};
			}
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not save your progress';
		}
	}

	async function scrollToChapter(id: string) {
		if (activeTab !== 'notes') {
			await selectTab('notes');
			await tick();
		}
		const element = document.getElementById(id);
		if (element) element.scrollIntoView({ behavior: 'smooth', block: 'start' });
	}

	function startQuiz(set: QuizSet) {
		quizSet = set;
		answers = Array.from({ length: set.questions.length }, () => -1);
		questionIndex = 0;
		attempt = null;
		quizError = '';
		quizOpen = true;
	}

	function closeQuiz() {
		quizOpen = false;
		quizSet = null;
		attempt = null;
	}

	function choose(optionIndex: number) {
		if (attempt) return;
		const next = [...answers];
		next[questionIndex] = optionIndex;
		answers = next;
	}

	async function nextQuestion() {
		if (!quizSet) return;
		if (answers[questionIndex] < 0) {
			quizError = 'Choose an answer before moving on.';
			return;
		}
		quizError = '';
		if (questionIndex < quizSet.questions.length - 1) {
			questionIndex += 1;
			return;
		}
		await finishQuiz();
	}

	async function finishQuiz() {
		if (!quizSet || submitting) return;
		if (answers.some((answer) => answer < 0)) {
			quizError = 'Answer every question before submitting.';
			return;
		}
		submitting = true;
		quizError = '';
		try {
			attempt = await submitQuizAttempt(jobId, order, quizSet.setNumber, answers);
			await load();
		} catch (err) {
			quizError = err instanceof Error ? err.message : 'Could not submit your quiz';
		} finally {
			submitting = false;
		}
	}

	function scorePercent(value: QuizAttempt): number {
		if (!value.total) return 0;
		return Math.round((value.score / value.total) * 100);
	}

	onMount(() => {
		if (!getStoredToken()) {
			goto('/login');
			return;
		}
		load();
		return () => {
			if (!completed) {
				void updateLessonProgress(jobId, order, 'IN_PROGRESS', elapsedSeconds(), 0);
			}
		};
	});
</script>

<svelte:head>
	<title>Gurukul AI — {lesson?.title ?? 'Lesson'}</title>
</svelte:head>

<svelte:window onclick={onWindowClick} onkeydown={onWindowKeydown} />

<AppShell active="library">
	{#if loading}
		<div class="wf-empty">Loading your lesson…</div>
	{:else if error}
		<p class="wf-error">{error}</p>
		<a class="wf-btn wf-btn-ghost" href={`/jobs/${jobId}`}>Back to study plan</a>
	{:else if lesson && detail}
		<nav class="breadcrumb" aria-label="Breadcrumb">
			<a href={`/jobs/${jobId}`}>{detail.syllabusTitle}</a>
			<span aria-hidden="true">/</span>
			<span>Lesson {lesson.order}</span>
		</nav>

		<header class="lesson-head">
			<div>
				<p class="wf-eyebrow">Lesson {lesson.order} of {detail.lessons.length}</p>
				<h1 class="wf-title">{lesson.title}</h1>
				<p class="wf-subtitle">{lesson.summary}</p>
				<div class="meta">
					<span class="wf-chip">{lesson.durationMinutes} min</span>
					<span class="wf-chip">{detail.job.options.language}</span>
					<span class="wf-chip">{detail.job.options.style.replace('_', ' ')}</span>
					{#if lesson.bestScore != null}
						<span class="wf-chip">Best quiz {lesson.bestScore}%</span>
					{/if}
				</div>
			</div>
			<div class="head-actions">
				<div class="download">
					<button
						class="wf-btn wf-btn-ghost"
						type="button"
						aria-haspopup="menu"
						aria-expanded={downloadOpen}
						disabled={exporting}
						onclick={() => (downloadOpen = !downloadOpen)}
					>
						{exporting ? 'Preparing…' : 'Download'}
						<span class="chev" aria-hidden="true">▾</span>
					</button>
					{#if downloadOpen}
						<div class="download-menu" role="menu" aria-label="Download lesson">
							<button type="button" role="menuitem" onclick={savePdf}>
								<span>PDF</span>
								<span class="menu-hint">Print-ready A4 document</span>
							</button>
							<button type="button" role="menuitem" onclick={saveDocx}>
								<span>DOCX</span>
								<span class="menu-hint">Editable Word file with images</span>
							</button>
							<button type="button" role="menuitem" onclick={saveMarkdown}>
								<span>Markdown</span>
								<span class="menu-hint">Original lesson source</span>
							</button>
						</div>
					{/if}
				</div>
				{#if completed}
					<span class="wf-badge wf-badge-completed">Completed</span>
				{:else}
					<button class="wf-btn wf-btn-primary" type="button" onclick={markComplete}>Mark lesson complete</button>
				{/if}
			</div>
		</header>

		<div class="classroom">
			<article class="wf-card lesson-body">
				<div
					class="tabs"
					role="tablist"
					aria-label="Lesson content"
					tabindex="0"
					onkeydown={onTabKeydown}
				>
					{#each tabs as tab (tab.id)}
						<button
							id={`tab-${tab.id}`}
							class="tab"
							class:is-active={activeTab === tab.id}
							role="tab"
							type="button"
							aria-selected={activeTab === tab.id}
							aria-controls={`panel-${tab.id}`}
							tabindex={activeTab === tab.id ? 0 : -1}
							onclick={() => selectTab(tab.id)}
						>
							{tab.label}
							{#if tab.id !== 'notes'}
								<span class="tab-badge">Soon</span>
							{/if}
						</button>
					{/each}
				</div>

				<div
					id="panel-notes"
					class="wf-prose tab-panel"
					role="tabpanel"
					aria-labelledby="tab-notes"
					tabindex="-1"
					hidden={activeTab !== 'notes'}
				>
					{@html bodyHtml}
				</div>

				<div
					id="panel-podcast"
					class="tab-panel placeholder"
					role="tabpanel"
					aria-labelledby="tab-podcast"
					tabindex="-1"
					hidden={activeTab !== 'podcast'}
				>
					<div class="placeholder-head">
						<h2 class="wf-section-title">Lesson podcast</h2>
						<p class="wf-small">
							A two-host conversation built from this lesson and narrated with Gemini TTS.
						</p>
					</div>
					<div class="pseudo-player">
						<span class="pseudo-play" aria-hidden="true">▶</span>
						<div class="wave" aria-hidden="true">
							{#each waveBars as height, index (index)}
								<span style={`height: ${height}%`}></span>
							{/each}
						</div>
						<span class="pseudo-time">{lesson.durationMinutes}:00</span>
					</div>
					<div class="placeholder-meta">
						<span class="wf-chip">2 hosts</span>
						<span class="wf-chip">{lesson.durationMinutes} min</span>
						<span class="wf-chip">{detail.job.options.language}</span>
					</div>
					<p class="wf-small muted">
						Podcast generation arrives with the media pipeline. This tab is the permanent home for
						the episode, transcript and player.
					</p>
				</div>

				<div
					id="panel-video"
					class="tab-panel placeholder"
					role="tabpanel"
					aria-labelledby="tab-video"
					tabindex="-1"
					hidden={activeTab !== 'video'}
				>
					<div class="placeholder-head">
						<h2 class="wf-section-title">Lesson video</h2>
						<p class="wf-small">
							An animated walkthrough of this lesson, generated from the same source material.
						</p>
					</div>
					<div class="video-frame" aria-hidden="true">
						<span class="pseudo-play">▶</span>
						<span class="video-note">Narrated animation · coming soon</span>
					</div>
					<ol class="pipeline">
						<li>Gemini TTS narration</li>
						<li>Timed transcript for scene sync</li>
						<li>Manim scene animation</li>
						<li>Muxed MP4 delivered from object storage</li>
					</ol>
				</div>

				<div class="lesson-footer">
					<div>
						<p class="wf-eyebrow">Keep going</p>
						<p class="wf-small">
							{completed
								? 'You finished this lesson. Review a quiz set or move to the next one.'
								: 'Mark the lesson complete when you are ready.'}
						</p>
					</div>
					<div class="footer-actions">
						{#if order > 1}
							<a
								class="wf-btn wf-btn-ghost"
								href={`/lesson/${jobId}/${order - 1}?tab=${activeTab}`}>Previous</a
							>
						{/if}
						{#if detail.lessons.some((item) => item.order === order + 1)}
							<a class="wf-btn wf-btn-primary" href={`/lesson/${jobId}/${order + 1}?tab=${activeTab}`}
								>Next lesson</a
							>
						{:else}
							<a class="wf-btn wf-btn-primary" href="/progress">View progress</a>
						{/if}
					</div>
				</div>
			</article>

			<aside class="rail">
				<section class="wf-card teacher">
					<div class="board" aria-hidden="true">
						<span class="board-label">Visual board</span>
						<span class="board-title">{lesson.title}</span>
						<ul class="board-points">
							{#each lesson.objectives.slice(0, 3) as objective (objective)}
								<li>{objective}</li>
							{/each}
						</ul>
					</div>
					<div class="teacher-copy">
						<p class="wf-eyebrow">Your AI teacher</p>
						<p class="wf-small">
							{detail.job.options.teacher || 'Patient mentor'} · {detail.job.options.level}
						</p>
					</div>
				</section>

				{#if chapters.length}
					<section class="wf-card">
						<h2 class="wf-section-title">Lesson chapters</h2>
						<ol class="chapters">
							{#each chapters as chapter, index (chapter.id)}
								<li>
									<button type="button" onclick={() => scrollToChapter(chapter.id)}>
										<span class="chapter-index">{index + 1}</span>
										<span>{chapter.title}</span>
									</button>
								</li>
							{/each}
						</ol>
					</section>
				{/if}

				<section class="wf-card">
					<div class="quiz-head">
						<div>
							<h2 class="wf-section-title">Quick check</h2>
							<p class="wf-small">30 questions per set. Answers are graded on the server.</p>
						</div>
					</div>
					{#if lesson.quizSets.length}
						<ul class="quiz-sets">
							{#each lesson.quizSets as set (set.setNumber)}
								<li>
									<div>
										<p class="quiz-name">Quiz set {set.setNumber}</p>
										<p class="wf-small">{set.questionCount} questions</p>
									</div>
									<button class="wf-btn wf-btn-soft" type="button" onclick={() => startQuiz(set)}>
										Start
									</button>
								</li>
							{/each}
						</ul>
					{:else}
						<p class="wf-small">Quiz sets will appear here once the planner finishes this lesson.</p>
					{/if}
				</section>

				<section class="wf-card">
					<h2 class="wf-section-title">Ask a doubt</h2>
					<p class="wf-small">
						Doubt clearing will connect to your AI tutor in the next milestone. For now, note the question
						you want to revisit.
					</p>
					<textarea class="wf-textarea doubt" placeholder="What part of this lesson is still unclear?"></textarea>
				</section>
			</aside>
		</div>
	{/if}
</AppShell>

{#if quizOpen && quizSet}
	<div class="wf-backdrop" role="presentation">
		<div class="quiz-modal" role="dialog" aria-modal="true" aria-labelledby="quiz-title" tabindex="-1">
			<div class="quiz-modal-head">
				<div>
					<p class="wf-eyebrow">Quick check · set {quizSet.setNumber}</p>
					<h2 id="quiz-title" class="wf-modal-title">
						{attempt ? 'Quiz result' : `Question ${questionIndex + 1} of ${quizSet.questions.length}`}
					</h2>
				</div>
				<button class="close" type="button" aria-label="Close quiz" onclick={closeQuiz}>×</button>
			</div>

			{#if attempt}
				<div class="result">
					<div class="score">
						<span class="score-value">{scorePercent(attempt)}%</span>
						<span class="wf-small">{attempt.score} of {attempt.total} correct</span>
					</div>
					<div class="review">
						{#each quizSet.questions as question, index (question.id)}
							{@const result = attempt.results[index]}
							<div class="review-item" class:is-correct={result?.isCorrect} class:is-wrong={result && !result.isCorrect}>
								<p class="review-question">
									{index + 1}. {@html renderInlineMarkdown(question.question)}
								</p>
								<p class="wf-small">
									Your answer:
									{@html renderInlineMarkdown(question.options[result?.selectedIndex ?? -1] ?? '—')}
									{#if result && !result.isCorrect}
										· Correct:
										{@html renderInlineMarkdown(question.options[result.correctIndex])}
									{/if}
								</p>
								{#if result?.explanation}
									<p class="review-explanation">{@html renderInlineMarkdown(result.explanation)}</p>
								{/if}
							</div>
						{/each}
					</div>
					<div class="quiz-actions">
						<button class="wf-btn wf-btn-ghost" type="button" onclick={closeQuiz}>Close</button>
						<button class="wf-btn wf-btn-primary" type="button" onclick={() => quizSet && startQuiz(quizSet)}>
							Try again
						</button>
					</div>
				</div>
			{:else}
				<div class="quiz-progress">
					<div class="wf-progress">
						<div
							class="wf-progress-bar"
							style={`width: ${((questionIndex + 1) / quizSet.questions.length) * 100}%`}
						></div>
					</div>
				</div>

				<p class="question">{@html renderInlineMarkdown(quizSet.questions[questionIndex].question)}</p>

				<div class="options">
					{#each quizSet.questions[questionIndex].options as option, index (index)}
						<button
							class="option"
							class:is-selected={answers[questionIndex] === index}
							type="button"
							onclick={() => choose(index)}
						>
							<span class="option-letter">{String.fromCharCode(65 + index)}</span>
							<span class="option-text">{@html renderInlineMarkdown(option)}</span>
						</button>
					{/each}
				</div>

				{#if quizError}
					<p class="wf-error">{quizError}</p>
				{/if}

				<div class="quiz-actions">
					<button
						class="wf-btn wf-btn-ghost"
						type="button"
						disabled={questionIndex === 0}
						onclick={() => (questionIndex -= 1)}
					>
						Back
					</button>
					<button class="wf-btn wf-btn-primary" type="button" onclick={nextQuestion} disabled={submitting}>
						{submitting
							? 'Checking…'
							: questionIndex === quizSet.questions.length - 1
								? 'Submit quiz'
								: 'Next question'}
					</button>
				</div>
			{/if}
		</div>
	</div>
{/if}

<style>
	.breadcrumb {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 13px;
		color: var(--text-subtle);
		margin-bottom: 14px;
	}
	.breadcrumb a {
		font-weight: 600;
		color: var(--text-muted);
	}
	.lesson-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 20px;
		margin-bottom: 22px;
		flex-wrap: wrap;
	}
	.lesson-head .wf-subtitle {
		margin-top: 8px;
		max-width: 700px;
	}
	.meta {
		display: flex;
		gap: 8px;
		flex-wrap: wrap;
		margin-top: 14px;
	}
	.head-actions {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.download {
		position: relative;
	}
	.chev {
		font-size: 10px;
		margin-left: 6px;
		color: var(--text-subtle);
	}
	.download-menu {
		position: absolute;
		right: 0;
		top: calc(100% + 6px);
		min-width: 240px;
		z-index: 20;
		display: flex;
		flex-direction: column;
		padding: 6px;
		background: var(--bg-surface);
		border: 1px solid var(--border);
		border-radius: 12px;
		box-shadow: var(--shadow);
	}
	.download-menu button {
		display: flex;
		flex-direction: column;
		gap: 2px;
		align-items: flex-start;
		width: 100%;
		text-align: left;
		padding: 9px 12px;
		border-radius: 8px;
		font-size: 13px;
		font-weight: 600;
		color: var(--text);
	}
	.download-menu button:hover,
	.download-menu button:focus-visible {
		background: var(--bg-surface-2);
	}
	.menu-hint {
		font-size: 11px;
		font-weight: 500;
		color: var(--text-subtle);
	}
	.classroom {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 330px;
		gap: 16px;
		align-items: start;
	}
	.lesson-body {
		padding: 30px;
	}
	.tabs {
		display: inline-flex;
		gap: 4px;
		padding: 4px;
		border-radius: 12px;
		background: var(--bg-muted);
		border: 1px solid var(--border);
		margin-bottom: 24px;
		max-width: 100%;
		overflow-x: auto;
	}
	.tab {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 8px 16px;
		border-radius: 9px;
		font-size: 13px;
		font-weight: 600;
		color: var(--text-muted);
		white-space: nowrap;
		transition: background 0.15s ease, color 0.15s ease;
	}
	.tab:hover {
		color: var(--text);
		background: var(--bg-surface-2);
	}
	.tab.is-active {
		background: var(--bg-surface);
		color: var(--text);
		box-shadow: 0 1px 2px rgb(16 24 40 / 8%);
	}
	.tab-badge {
		font-size: 9px;
		font-weight: 700;
		letter-spacing: 0.6px;
		text-transform: uppercase;
		padding: 2px 6px;
		border-radius: 9999px;
		background: var(--accent-soft);
		color: var(--text-muted);
		border: 1px solid var(--border);
	}
	.tab-panel {
		min-height: 320px;
	}
	.tab-panel[hidden] {
		display: none;
	}
	.placeholder {
		display: flex;
		flex-direction: column;
		gap: 18px;
	}
	.placeholder-head {
		display: flex;
		flex-direction: column;
		gap: 6px;
		max-width: 560px;
	}
	.pseudo-player {
		display: flex;
		align-items: center;
		gap: 14px;
		padding: 14px 16px;
		border: 1px dashed var(--border-strong);
		border-radius: 14px;
		background: var(--bg-surface-2);
	}
	.pseudo-play {
		width: 40px;
		height: 40px;
		border-radius: 9999px;
		background: var(--accent);
		color: var(--accent-contrast);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 13px;
		opacity: 0.55;
		flex-shrink: 0;
	}
	.wave {
		display: flex;
		align-items: flex-end;
		gap: 3px;
		height: 40px;
		flex: 1;
		overflow: hidden;
	}
	.wave span {
		flex: 1;
		min-width: 2px;
		border-radius: 9999px;
		background: var(--border-strong);
		opacity: 0.7;
	}
	.pseudo-time {
		font-size: 12px;
		color: var(--text-subtle);
		font-variant-numeric: tabular-nums;
	}
	.placeholder-meta {
		display: flex;
		gap: 8px;
		flex-wrap: wrap;
	}
	.muted {
		color: var(--text-subtle);
		max-width: 620px;
	}
	.video-frame {
		position: relative;
		aspect-ratio: 16 / 9;
		border-radius: 16px;
		border: 1px dashed var(--border-strong);
		background: linear-gradient(135deg, var(--bg-muted), var(--bg-surface-2));
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 10px;
	}
	.video-frame .pseudo-play {
		width: 52px;
		height: 52px;
		font-size: 16px;
	}
	.video-note {
		font-size: 12px;
		color: var(--text-subtle);
	}
	.pipeline {
		margin: 0;
		padding-left: 20px;
		display: flex;
		flex-direction: column;
		gap: 6px;
		font-size: 13px;
		color: var(--text-muted);
	}
	.lesson-footer {
		margin-top: 30px;
		padding-top: 20px;
		border-top: 1px solid var(--border);
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		flex-wrap: wrap;
	}
	.footer-actions {
		display: flex;
		gap: 8px;
	}
	.rail {
		display: flex;
		flex-direction: column;
		gap: 14px;
		position: sticky;
		top: 92px;
	}
	.board {
		border-radius: 14px;
		padding: 18px;
		background: linear-gradient(135deg, var(--accent-soft), var(--bg-surface-2));
		border: 1px solid var(--border);
		display: flex;
		flex-direction: column;
		gap: 6px;
		min-height: 150px;
	}
	.board-label {
		font-size: 10px;
		font-weight: 700;
		letter-spacing: 1.2px;
		text-transform: uppercase;
		color: var(--text-subtle);
	}
	.board-title {
		font-size: 16px;
		font-weight: 700;
		letter-spacing: -0.3px;
	}
	.board-points {
		margin: 6px 0 0;
		padding-left: 17px;
		font-size: 12px;
		line-height: 19px;
		color: var(--text-muted);
	}
	.teacher-copy {
		margin-top: 12px;
	}
	.chapters {
		list-style: none;
		padding: 0;
		margin: 12px 0 0;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.chapters button {
		display: flex;
		align-items: center;
		gap: 10px;
		width: 100%;
		text-align: left;
		padding: 8px;
		border-radius: 10px;
		font-size: 13px;
		font-weight: 600;
		color: var(--text-muted);
	}
	.chapters button:hover {
		background: var(--bg-surface-2);
		color: var(--text);
	}
	.chapter-index {
		width: 22px;
		height: 22px;
		border-radius: 9999px;
		background: var(--bg-muted);
		border: 1px solid var(--border);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 11px;
		flex-shrink: 0;
	}
	.quiz-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 12px;
	}
	.quiz-sets {
		list-style: none;
		padding: 0;
		margin: 14px 0 0;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.quiz-sets li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 10px 12px;
		border: 1px solid var(--border);
		border-radius: 12px;
		background: var(--bg-surface-2);
	}
	.quiz-name {
		font-size: 13px;
		font-weight: 700;
	}
	.doubt {
		margin-top: 12px;
		min-height: 78px;
	}
	.quiz-modal {
		width: 100%;
		max-width: 720px;
		max-height: 88vh;
		overflow-y: auto;
		background: var(--modal-bg);
		color: var(--modal-text);
		border: 1px solid var(--modal-border);
		border-radius: 20px;
		box-shadow: var(--shadow);
		padding: 26px;
	}
	.quiz-modal-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 16px;
	}
	.close {
		width: 34px;
		height: 34px;
		border-radius: 10px;
		font-size: 20px;
		color: var(--text-subtle);
	}
	.close:hover {
		background: var(--bg-surface-2);
	}
	.quiz-progress {
		margin: 18px 0 16px;
	}
	.question {
		font-size: 17px;
		font-weight: 600;
		line-height: 26px;
		margin-bottom: 16px;
	}
	.options {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.option {
		display: flex;
		align-items: flex-start;
		gap: 12px;
		width: 100%;
		text-align: left;
		padding: 13px 14px;
		border-radius: 12px;
		border: 1px solid var(--border);
		background: var(--bg-surface-2);
		font-size: 14px;
		line-height: 21px;
		color: var(--text);
		transition: border-color 0.15s ease, background 0.15s ease;
	}
	.option:hover {
		border-color: var(--border-strong);
	}
	.option.is-selected {
		border-color: var(--accent);
		background: var(--accent-soft);
	}
	.option-letter {
		width: 24px;
		height: 24px;
		border-radius: 9999px;
		border: 1px solid var(--border);
		background: var(--bg-surface);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 12px;
		font-weight: 700;
		flex-shrink: 0;
	}
	.option-text {
		min-width: 0;
	}
	.option-text :global(.katex),
	.question :global(.katex),
	.review-question :global(.katex),
	.wf-small :global(.katex) {
		font-size: 1em;
	}
	.option-text :global(.katex-display),
	.question :global(.katex-display) {
		margin: 6px 0;
		overflow-x: auto;
		overflow-y: hidden;
	}
	.quiz-actions {
		display: flex;
		justify-content: space-between;
		gap: 10px;
		margin-top: 18px;
	}
	.result {
		margin-top: 18px;
		display: flex;
		flex-direction: column;
		gap: 16px;
	}
	.score {
		display: flex;
		align-items: baseline;
		gap: 10px;
	}
	.score-value {
		font-size: 38px;
		font-weight: 700;
		letter-spacing: -1.2px;
	}
	.review {
		display: flex;
		flex-direction: column;
		gap: 8px;
		max-height: 46vh;
		overflow-y: auto;
		padding-right: 4px;
	}
	.review-item {
		padding: 12px 14px;
		border-radius: 12px;
		border: 1px solid var(--border);
		background: var(--bg-surface-2);
	}
	.review-item.is-correct {
		border-color: #b9e2d6;
	}
	.review-item.is-wrong {
		border-color: var(--danger-border);
	}
	.review-question {
		font-size: 13px;
		font-weight: 600;
		line-height: 20px;
		margin-bottom: 4px;
	}
	.review-explanation {
		margin-top: 4px;
		font-size: 12px;
		line-height: 19px;
		color: var(--text-subtle);
	}
	@media (max-width: 1040px) {
		.classroom {
			grid-template-columns: 1fr;
		}
		.rail {
			position: static;
		}
		.tabs {
			display: flex;
		}
		.lesson-body {
			padding: 22px;
		}
	}
</style>
