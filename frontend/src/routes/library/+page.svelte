<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getStoredToken } from '#lib/auth';
	import AppShell from '#lib/components/AppShell.svelte';
	import {
		deleteStudyMaterial,
		formatDate,
		listPlannerJobs,
		listStudyMaterials,
		uploadStudyMaterial,
		type PlannerJobSummary,
		type StudyMaterial
	} from '#lib/planner';

	let tab = $state<'materials' | 'lessons'>('materials');
	let materials = $state<StudyMaterial[]>([]);
	let jobs = $state<PlannerJobSummary[]>([]);
	let loading = $state(true);
	let error = $state('');
	let uploading = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);

	async function load() {
		try {
			[materials, jobs] = await Promise.all([listStudyMaterials(), listPlannerJobs()]);
			error = '';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not load your library';
		} finally {
			loading = false;
		}
	}

	async function onFileChange(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		const files = Array.from(input.files ?? []);
		input.value = '';
		if (!files.length) return;
		uploading = true;
		try {
			for (const file of files) {
				const material = await uploadStudyMaterial(file);
				materials = [material, ...materials];
			}
			error = '';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Upload failed';
		} finally {
			uploading = false;
		}
	}

	async function removeMaterial(id: string) {
		try {
			await deleteStudyMaterial(id);
			materials = materials.filter((material) => material.id !== id);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not remove that material';
		}
	}

	function sizeLabel(size?: number | null): string {
		if (!size) return '—';
		if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`;
		return `${(size / 1024 / 1024).toFixed(1)} MB`;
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
	<title>Gurukul AI — My Library</title>
</svelte:head>

<AppShell active="library">
	<header class="head">
		<div>
			<p class="wf-eyebrow">My library</p>
			<h1 class="wf-title">Everything you are learning from</h1>
			<p class="wf-subtitle">Uploaded materials and the study plans built from them.</p>
		</div>
		<div class="head-actions">
			<input
				bind:this={fileInput}
				class="sr-only"
				type="file"
				accept=".pdf,.docx,.pptx,.txt,.md"
				multiple
				tabindex="-1"
				aria-hidden="true"
				onchange={onFileChange}
			/>
			<button class="wf-btn wf-btn-primary" type="button" onclick={() => fileInput?.click()} disabled={uploading}>
				{uploading ? 'Uploading…' : 'Upload material'}
			</button>
		</div>
	</header>

	{#if error}
		<p class="wf-error">{error}</p>
	{/if}

	<div class="tabs">
		<button class="tab" class:is-active={tab === 'materials'} type="button" onclick={() => (tab = 'materials')}>
			Materials · {materials.length}
		</button>
		<button class="tab" class:is-active={tab === 'lessons'} type="button" onclick={() => (tab = 'lessons')}>
			Study plans · {jobs.length}
		</button>
	</div>

	{#if loading}
		<div class="wf-empty">Loading your library…</div>
	{:else if tab === 'materials'}
		{#if !materials.length}
			<div class="wf-empty">
				No materials yet. Upload a PDF, DOCX, or PPTX to turn it into a lesson.
			</div>
		{:else}
			<div class="grid">
				{#each materials as material (material.id)}
					<article class="wf-card item">
						<div class="item-icon" aria-hidden="true">▤</div>
						<div class="item-copy">
							<h2 class="item-title">{material.filename}</h2>
							<p class="wf-small">
								{sizeLabel(material.size)} · {material.contentType || 'file'} · {formatDate(material.createdAt)}
							</p>
							<div class="item-meta">
								<span class={`wf-badge wf-badge-${material.status === 'error' ? 'failed' : 'completed'}`}>
									{material.status}
								</span>
								{#each material.chapters as chapter (chapter)}
									<span class="wf-chip">{chapter}</span>
								{/each}
							</div>
						</div>
						<div class="item-actions">
							<a class="wf-btn wf-btn-ghost" href="/new">Use in lesson</a>
							<button class="icon-button" type="button" aria-label={`Delete ${material.filename}`} onclick={() => removeMaterial(material.id)}>
								×
							</button>
						</div>
					</article>
				{/each}
			</div>
		{/if}
	{:else}
		{#if !jobs.length}
			<div class="wf-empty">
				No study plans yet. <a href="/new">Create your first lesson</a>.
			</div>
		{:else}
			<div class="grid">
				{#each jobs as job (job.id)}
					<a class="wf-card item item-link" href={`/jobs/${job.id}`}>
						<div class="item-icon" aria-hidden="true">✦</div>
						<div class="item-copy">
							<h2 class="item-title">{job.title}</h2>
							<p class="wf-small">{job.prompt}</p>
							<div class="item-meta">
								<span class={`wf-badge wf-badge-${job.status.toLowerCase()}`}>
									{job.status === 'COMPLETED' ? 'Ready' : job.status === 'PROCESSING' ? `${job.progressPercent}%` : job.status}
								</span>
								<span class="wf-chip">{job.lessonCount} lessons</span>
								<span class="wf-chip">{job.quizSetCount} quiz sets</span>
								<span class="wf-chip">{formatDate(job.createdAt)}</span>
							</div>
						</div>
						<span class="item-arrow" aria-hidden="true">→</span>
					</a>
				{/each}
			</div>
		{/if}
	{/if}
</AppShell>

<style>
	.head {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 20px;
		margin-bottom: 22px;
		flex-wrap: wrap;
	}
	.head .wf-subtitle {
		margin-top: 8px;
	}
	.tabs {
		display: inline-flex;
		gap: 4px;
		background: var(--bg-muted);
		padding: 4px;
		border-radius: 12px;
		margin-bottom: 18px;
	}
	.tab {
		padding: 9px 16px;
		border-radius: 9px;
		font-size: 13px;
		font-weight: 600;
		color: var(--text-muted);
	}
	.tab.is-active {
		background: var(--bg-surface);
		color: var(--text);
		box-shadow: var(--shadow);
	}
	.grid {
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.item {
		display: flex;
		align-items: flex-start;
		gap: 16px;
	}
	.item-link {
		text-decoration: none;
		transition: transform 0.15s ease, filter 0.15s ease;
	}
	.item-link:hover {
		transform: translateY(-1px);
		filter: brightness(1.02);
	}
	.item-icon {
		width: 44px;
		height: 44px;
		border-radius: 12px;
		background: var(--accent-soft);
		border: 1px solid var(--border);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 18px;
		flex-shrink: 0;
	}
	.item-copy {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 5px;
	}
	.item-title {
		font-size: 16px;
		font-weight: 700;
		letter-spacing: -0.2px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.item-meta {
		display: flex;
		align-items: center;
		gap: 6px;
		flex-wrap: wrap;
		margin-top: 4px;
	}
	.item-actions {
		display: flex;
		align-items: center;
		gap: 8px;
		flex-shrink: 0;
	}
	.item-arrow {
		font-size: 20px;
		color: var(--accent);
		align-self: center;
	}
	.icon-button {
		width: 34px;
		height: 34px;
		border-radius: 10px;
		font-size: 18px;
		color: var(--text-subtle);
	}
	.icon-button:hover {
		background: var(--danger-bg);
		color: var(--danger);
	}
	@media (max-width: 680px) {
		.item {
			flex-wrap: wrap;
		}
		.item-actions {
			width: 100%;
			justify-content: flex-end;
		}
	}
</style>
