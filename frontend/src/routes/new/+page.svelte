<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getStoredToken } from '#lib/auth';
	import AppShell from '#lib/components/AppShell.svelte';
	import { takeIntake } from '#lib/intake';
	import {
		createPlannerJob,
		deleteStudyMaterial,
		listStudyMaterials,
		uploadStudyMaterial,
		type PlanOptions,
		type StudyMaterial
	} from '#lib/planner';

	type UploadState = {
		name: string;
		status: 'uploading' | 'done' | 'error';
		error?: string;
	};

	let mode = $state<'material' | 'topic'>('material');
	let prompt = $state('');
	let instructions = $state('');
	let level = $state<PlanOptions['level']>('beginner');
	let timeMinutes = $state(20);
	let language = $state('english');
	let style = $state('concept_first');
	let teacher = $state('');

	let materials = $state<StudyMaterial[]>([]);
	let uploads = $state<UploadState[]>([]);
	let selectedIds = $state<string[]>([]);
	let loading = $state(true);
	let submitting = $state(false);
	let error = $state('');
	let dragOver = $state(false);
	let fileInput = $state<HTMLInputElement | null>(null);

	async function loadMaterials() {
		try {
			materials = await listStudyMaterials();
			selectedIds = materials.slice(0, 3).map((material) => material.id);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not load your library';
		} finally {
			loading = false;
		}
	}

	async function handleFiles(files: File[]) {
		const accepted = files.slice(0, Math.max(0, 3 - materials.length));
		if (accepted.length === 0) {
			error = 'You can attach up to 3 study materials per lesson.';
			return;
		}
		for (const file of accepted) {
			const entry: UploadState = { name: file.name, status: 'uploading' };
			uploads = [...uploads, entry];
			try {
				const material = await uploadStudyMaterial(file);
				materials = [material, ...materials];
				selectedIds = [material.id, ...selectedIds].slice(0, 3);
				uploads = uploads.map((upload) =>
					upload.name === file.name && upload.status === 'uploading'
						? { ...upload, status: 'done' }
						: upload
				);
			} catch (err) {
				const message = err instanceof Error ? err.message : 'Upload failed';
				uploads = uploads.map((upload) =>
					upload.name === file.name && upload.status === 'uploading'
						? { ...upload, status: 'error', error: message }
						: upload
				);
			}
		}
	}

	function onFileChange(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		const files = Array.from(input.files ?? []);
		input.value = '';
		if (files.length) handleFiles(files);
	}

	function onDrop(event: DragEvent) {
		event.preventDefault();
		dragOver = false;
		const files = Array.from(event.dataTransfer?.files ?? []);
		if (files.length) handleFiles(files);
	}

	function toggleMaterial(id: string) {
		selectedIds = selectedIds.includes(id)
			? selectedIds.filter((value) => value !== id)
			: [...selectedIds, id].slice(0, 3);
	}

	async function removeMaterial(id: string) {
		try {
			await deleteStudyMaterial(id);
			materials = materials.filter((material) => material.id !== id);
			selectedIds = selectedIds.filter((value) => value !== id);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not remove that material';
		}
	}

	async function submit() {
		if (submitting) return;
		error = '';
		if (!prompt.trim()) {
			error = 'Add a topic or a short goal for this lesson.';
			return;
		}
		if (mode === 'material' && selectedIds.length === 0) {
			error = 'Upload or select at least one study material, or switch to Learn a topic.';
			return;
		}

		const fullPrompt = instructions.trim()
			? `${prompt.trim()}\n\nSpecial instructions: ${instructions.trim()}`
			: prompt.trim();

		submitting = true;
		try {
			const job = await createPlannerJob({
				prompt: fullPrompt,
				materialIds: selectedIds,
				options: {
					level,
					timeMinutes,
					language,
					style,
					teacher: teacher.trim() || null
				}
			});
			goto(`/jobs/${job.id}`);
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not create your lesson';
			submitting = false;
		}
	}

	onMount(() => {
		if (!getStoredToken()) {
			goto('/login');
			return;
		}
		const handoff = takeIntake();
		if (handoff.prompt) {
			prompt = handoff.prompt;
			mode = 'topic';
		}
		loadMaterials().then(() => {
			if (handoff.files.length) handleFiles(handoff.files);
		});
	});

	const levels: { value: PlanOptions['level']; label: string }[] = [
		{ value: 'beginner', label: 'Beginner' },
		{ value: 'intermediate', label: 'Intermediate' },
		{ value: 'advanced', label: 'Advanced' }
	];

	const styles = [
		{ value: 'concept_first', label: 'Concept first' },
		{ value: 'example_first', label: 'Example first' },
		{ value: 'exam_focused', label: 'Exam focused' },
		{ value: 'story_based', label: 'Story based' }
	];
</script>

<svelte:head>
	<title>Gurukul AI — New lesson</title>
</svelte:head>

<AppShell active="new">
	<header class="head">
		<p class="wf-eyebrow">New lesson studio</p>
		<h1 class="wf-title">Build a lesson around your syllabus</h1>
		<p class="wf-subtitle">
			Upload your notes or describe a topic. Your AI teacher will shape a lesson plan, teach it, and check your
			understanding with quizzes.
		</p>
	</header>

	{#if error}
		<p class="wf-error">{error}</p>
	{/if}

	<div class="studio">
		<section class="wf-card step">
			<div class="step-head">
				<span class="step-number">1</span>
				<div>
					<h2 class="wf-section-title">Materials</h2>
					<p class="wf-small">Use your syllabus, notes, or start from a topic.</p>
				</div>
			</div>

			<div class="tabs" role="tablist" aria-label="Lesson source">
				<button
					class="tab"
					class:is-active={mode === 'material'}
					type="button"
					role="tab"
					aria-selected={mode === 'material'}
					onclick={() => (mode = 'material')}
				>
					Upload syllabus
				</button>
				<button
					class="tab"
					class:is-active={mode === 'topic'}
					type="button"
					role="tab"
					aria-selected={mode === 'topic'}
					onclick={() => (mode = 'topic')}
				>
					Learn a topic
				</button>
			</div>

			{#if mode === 'material'}
				<div
					class="dropzone"
					class:drag-over={dragOver}
					role="button"
					tabindex="0"
					onclick={() => fileInput?.click()}
					onkeydown={(event) => (event.key === 'Enter' || event.key === ' ') && fileInput?.click()}
					ondragover={(event) => {
						event.preventDefault();
						dragOver = true;
					}}
					ondragleave={() => (dragOver = false)}
					ondrop={onDrop}
				>
					<span class="drop-icon" aria-hidden="true">↑</span>
					<span class="drop-title">Drop a PDF, DOCX, or PPTX here</span>
					<span class="wf-small">or click to browse — up to 3 files per lesson</span>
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
				</div>

				{#if uploads.length}
					<ul class="uploads">
						{#each uploads as upload (upload.name + upload.status)}
							<li class:is-error={upload.status === 'error'}>
								<span>{upload.name}</span>
								<span class="upload-state">
									{upload.status === 'uploading'
										? 'Uploading…'
										: upload.status === 'done'
											? 'Ready'
											: upload.error}
								</span>
							</li>
						{/each}
					</ul>
				{/if}

				{#if loading}
					<p class="wf-small">Loading your library…</p>
				{:else if materials.length}
					<ul class="materials">
						{#each materials as material (material.id)}
							<li class:is-selected={selectedIds.includes(material.id)}>
								<button class="material-pick" type="button" onclick={() => toggleMaterial(material.id)}>
									<span class="material-icon" aria-hidden="true">▤</span>
									<span class="material-copy">
										<span class="material-name">{material.filename}</span>
										<span class="wf-small">
											{material.size ? `${(material.size / 1024 / 1024).toFixed(1)} MB` : 'Uploaded'} ·
											{material.status}
										</span>
									</span>
									<span class="material-check" aria-hidden="true">
										{selectedIds.includes(material.id) ? '✓' : ''}
									</span>
								</button>
								<button
									class="material-remove"
									type="button"
									aria-label={`Remove ${material.filename}`}
									onclick={() => removeMaterial(material.id)}
								>
									×
								</button>
							</li>
						{/each}
					</ul>
				{:else}
					<div class="wf-empty">No materials yet. Upload one above to get started.</div>
				{/if}
			{/if}

			<label class="field">
				<span class="wf-label">{mode === 'material' ? 'What should the lesson focus on?' : 'What do you want to learn?'}</span>
				<textarea
					class="wf-textarea"
					bind:value={prompt}
					placeholder="e.g. Help me understand matter in our surroundings for my Class 9 science exam"
				></textarea>
			</label>

			<label class="field">
				<span class="wf-label">Special instructions (optional)</span>
				<input
					class="wf-input"
					bind:value={instructions}
					placeholder="e.g. Use simple examples, avoid jargon, include exam questions"
				/>
			</label>
		</section>

		<section class="wf-card step">
			<div class="step-head">
				<span class="step-number">2</span>
				<div>
					<h2 class="wf-section-title">Teaching preferences</h2>
					<p class="wf-small">Tune the pace and style of your lesson.</p>
				</div>
			</div>

			<div class="options">
				<label class="field">
					<span class="wf-label">Your level</span>
					<select class="wf-select" bind:value={level}>
						{#each levels as item (item.value)}
							<option value={item.value}>{item.label}</option>
						{/each}
					</select>
				</label>

				<label class="field">
					<span class="wf-label">Lesson time</span>
					<select class="wf-select" bind:value={timeMinutes}>
						{#each [10, 20, 30, 45, 60] as minutes (minutes)}
							<option value={minutes}>{minutes} minutes</option>
						{/each}
					</select>
				</label>

				<label class="field">
					<span class="wf-label">Language</span>
					<select class="wf-select" bind:value={language}>
						<option value="english">English</option>
						<option value="hindi">Hindi</option>
						<option value="hinglish">Hinglish</option>
					</select>
				</label>

				<label class="field">
					<span class="wf-label">Teaching style</span>
					<select class="wf-select" bind:value={style}>
						{#each styles as item (item.value)}
							<option value={item.value}>{item.label}</option>
						{/each}
					</select>
				</label>

				<label class="field field-wide">
					<span class="wf-label">Teacher persona (optional)</span>
					<input class="wf-input" bind:value={teacher} placeholder="e.g. Friendly mentor, exam coach" />
				</label>
			</div>

			<div class="summary">
				<div>
					<p class="wf-small">Ready to build</p>
					<p class="summary-title">{prompt.trim() || 'Your lesson'}</p>
				</div>
				<div class="summary-meta">
					<span class="wf-chip">{selectedIds.length} materials</span>
					<span class="wf-chip">{timeMinutes} min</span>
					<span class="wf-chip">{level}</span>
				</div>
			</div>

			<button class="wf-btn wf-btn-primary submit" type="button" onclick={submit} disabled={submitting}>
				{submitting ? 'Building your lesson…' : 'Generate lesson plan'}
			</button>
		</section>
	</div>
</AppShell>

<style>
	.head {
		margin-bottom: 24px;
		max-width: 720px;
	}
	.head .wf-subtitle {
		margin-top: 8px;
	}
	.studio {
		display: grid;
		grid-template-columns: 1.25fr 1fr;
		gap: 16px;
		align-items: start;
	}
	.step {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}
	.step-head {
		display: flex;
		align-items: flex-start;
		gap: 12px;
	}
	.step-number {
		width: 28px;
		height: 28px;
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
	.tabs {
		display: flex;
		gap: 6px;
		background: var(--bg-muted);
		padding: 4px;
		border-radius: 12px;
	}
	.tab {
		flex: 1;
		padding: 8px 12px;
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
	.dropzone {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 6px;
		padding: 26px 18px;
		border: 1.5px dashed var(--border-strong);
		border-radius: 16px;
		background: var(--bg-surface-2);
		text-align: center;
		cursor: pointer;
		transition: border-color 0.15s ease, background 0.15s ease;
	}
	.dropzone:hover,
	.dropzone.drag-over {
		border-color: var(--accent);
		background: var(--accent-soft);
	}
	.drop-icon {
		width: 38px;
		height: 38px;
		border-radius: 9999px;
		background: var(--bg-surface);
		border: 1px solid var(--border);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 18px;
		font-weight: 700;
		color: var(--text-muted);
	}
	.drop-title {
		font-size: 14px;
		font-weight: 600;
	}
	.uploads,
	.materials {
		list-style: none;
		padding: 0;
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.uploads li {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		font-size: 12px;
		color: var(--text-muted);
		padding: 8px 12px;
		border-radius: 10px;
		background: var(--bg-surface-2);
	}
	.uploads li.is-error {
		color: var(--danger);
	}
	.upload-state {
		font-weight: 600;
	}
	.materials li {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 10px;
		border: 1px solid var(--border);
		border-radius: 12px;
		background: var(--bg-surface-2);
	}
	.materials li.is-selected {
		border-color: var(--accent);
		background: var(--accent-soft);
	}
	.material-pick {
		display: flex;
		align-items: center;
		gap: 10px;
		flex: 1;
		min-width: 0;
		text-align: left;
	}
	.material-icon {
		width: 30px;
		height: 30px;
		border-radius: 8px;
		background: var(--bg-surface);
		border: 1px solid var(--border);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 14px;
		color: var(--text-muted);
		flex-shrink: 0;
	}
	.material-copy {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.material-name {
		font-size: 13px;
		font-weight: 600;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.material-check {
		margin-left: auto;
		font-size: 13px;
		font-weight: 700;
		color: var(--accent);
	}
	.material-remove {
		width: 26px;
		height: 26px;
		border-radius: 8px;
		font-size: 16px;
		color: var(--text-subtle);
		flex-shrink: 0;
	}
	.material-remove:hover {
		background: var(--bg-muted);
		color: var(--danger);
	}
	.field {
		display: block;
	}
	.options {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 12px;
	}
	.field-wide {
		grid-column: 1 / -1;
	}
	.summary {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 14px;
		border-radius: 12px;
		background: var(--bg-surface-2);
		border: 1px solid var(--border);
		flex-wrap: wrap;
	}
	.summary-title {
		font-size: 14px;
		font-weight: 700;
		max-width: 260px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.summary-meta {
		display: flex;
		gap: 6px;
		flex-wrap: wrap;
	}
	.submit {
		width: 100%;
	}
	@media (max-width: 1000px) {
		.studio {
			grid-template-columns: 1fr;
		}
	}
	@media (max-width: 520px) {
		.options {
			grid-template-columns: 1fr;
		}
	}
</style>
