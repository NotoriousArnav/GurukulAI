<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { authToken, clearAuth, getStoredToken } from '#lib/auth';
	import { setIntake } from '#lib/intake';
	import ThemeToggle from '#lib/components/ThemeToggle.svelte';
	import Antigravity from '#lib/components/Antigravity.svelte';
	import { theme } from '#lib/theme';
	import TechText from '#lib/components/TechText.svelte';
	import CardSwap from '#lib/components/CardSwap.svelte';

	const swapItems = [
		{ title: 'Master new topics', image: '/figma/landing-bulb.svg' },
		{ title: 'Study your syllabus', image: '/figma/landing-book.svg' },
		{ title: 'Quick concept check', image: '/figma/landing-quiz.svg' }
	];

	const starters = [
		{
			label: 'Teach me a new topic from basics',
			icon: '/figma/landing-bulb.svg',
			tone: 'tone-1',
			iconSize: 16
		},
		{
			label: 'Help me study my college syllabus',
			icon: '/figma/landing-book.svg',
			tone: 'tone-2',
			iconSize: 16
		},
		{
			label: "Explain a concept I'm confused about",
			icon: '/figma/landing-quiz.svg',
			tone: 'tone-3',
			iconSize: 16
		}
	];

	let prompt = $state('');
	let files = $state<File[]>([]);
	let fileInput = $state<HTMLInputElement | null>(null);
	let loggedIn = $state(false);
	let showAuthModal = $state(false);
	let promptGatePassed = $state(false); // true once we've shown/triggered gate for current long prompt

	onMount(() => {
		// Signed-in learners belong in the app, not on the marketing page.
		if (getStoredToken()) {
			goto('/dashboard', { replaceState: true });
			return;
		}
		const unsub = authToken.subscribe((v) => {
			loggedIn = !!v;
			if (loggedIn) {
				showAuthModal = false;
				goto('/dashboard', { replaceState: true });
			}
		});
		return unsub;
	});

	function closeAuthModal() {
		showAuthModal = false;
	}

	function signOut() {
		clearAuth();
		prompt = '';
		files = [];
		promptGatePassed = false;
		showAuthModal = false;
	}

	function handlePromptInput() {
		if (loggedIn) return;
		if (prompt.length <= 20) {
			promptGatePassed = false;
			showAuthModal = false;
			return;
		}
		// Show when user crosses the 20-char threshold.
		if (!promptGatePassed) {
			showAuthModal = true;
			promptGatePassed = true;
		}
	}

	function handlePlusClick() {
		// Logged-out: force auth modal. Logged-in: keep file attach behavior.
		if (!loggedIn) {
			showAuthModal = true;
			return;
		}
		fileInput?.click();
	}

	function handleSubmit() {
		if (!loggedIn) {
			showAuthModal = true;
			return;
		}
		if (!prompt.trim() && files.length === 0) {
			showAuthModal = false;
			fileInput?.click();
			return;
		}
		setIntake({ prompt: prompt.trim(), files });
		prompt = '';
		files = [];
		promptGatePassed = false;
		goto('/new');
	}

	function handleFilesChange(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		const selected = Array.from(input.files ?? []);
		if (selected.length === 0) return;
		const existing = new Set(files.map((f) => `${f.name}:${f.size}:${f.lastModified}`));
		const merged = [...files];
		for (const f of selected) {
			const key = `${f.name}:${f.size}:${f.lastModified}`;
			if (!existing.has(key)) merged.push(f);
		}
		files = merged;
		input.value = '';
	}

	function removeFile(index: number) {
		files = files.filter((_, i) => i !== index);
	}

	function fileLabel(file: File): string {
		return file.name;
	}

	function handleStarterClick(label: string) {
		prompt = label;
		if (loggedIn) return;
		if (label.length <= 20) {
			promptGatePassed = false;
			return;
		}
		if (!promptGatePassed) {
			showAuthModal = true;
			promptGatePassed = true;
		}
	}

	function handleWindowKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape' && showAuthModal) closeAuthModal();
	}
</script>

<svelte:window onkeydown={handleWindowKeydown} />

<svelte:head>
	<title>Gurukul AI — Learn with your AI teacher</title>
</svelte:head>

<div class="page" data-node-id="34:3">
	<div class="page-antigravity" aria-hidden="true">
		<Antigravity
			colors={$theme === 'dark' ? ['#b6cbff', '#8fb0ff', '#dce8f5'] : ['#2a3550', '#6b7ea8', '#b6cbff']}
			count={1100}
			magnetRadius={9}
			ringRadius={7}
			particleSize={0.8}
			fieldStrength={10}
			ambient={0.28}
			autoAnimate={true}
			lightMode={$theme !== 'dark'}
			opacity={$theme === 'dark' ? 0.9 : 0.65}
		/>
	</div>
	<header class="nav" data-node-id="34:4">
		<a class="brand" href="/" data-node-id="34:5" aria-label="Gurukul AI home">
			<span class="brand-mark" data-node-id="34:6">
				<img src="/figma/landing-mark.svg" alt="" width="14" height="14" />
			</span>
			<span class="brand-name" data-node-id="34:9">Gurukul AI</span>
		</a>
		<div class="nav-actions" data-node-id="34:10">
			<ThemeToggle />
			{#if loggedIn}
				<a class="sign-in-btn" href="/dashboard" data-node-id="34:11" aria-label="Go to dashboard">
					<span data-node-id="34:12">Dashboard</span>
				</a>
				<button class="logout-btn" type="button" onclick={signOut}>Sign out</button>
			{:else}
				<a class="sign-in-btn" href="/login" data-node-id="34:11">
					<span data-node-id="34:12">Sign in</span>
				</a>
			{/if}
		</div>
	</header>

	<main class="hero" data-node-id="34:13">
		<div class="hero-wash" aria-hidden="true" data-node-id="34:14">
			<img src="/figma/landing-wash.svg" alt="" class="hero-wash-img" />
		</div>

		<div class="hero-inner" data-node-id="34:15">
			<div class="intro" data-node-id="34:16">

				<div class="headline-tech" aria-hidden="true">
					<TechText
						text="Gurukul AI"
						fontWeight={700}
						fontSize={96}
						reveal="letter"
						dashLength={2}
						dashGap={2}
						specks={24}
						intro="type"
						introDuration={2.2}
						clickKick
						fontFamily="'Plus Jakarta Sans', ui-sans-serif, system-ui, sans-serif"
						letterSpacing={-0.04}
						color={$theme === 'dark' ? '#edf3ff' : '#2a3550'}
						accentColor={$theme === 'dark' ? '#b6cbff' : '#6b7ea8'}
						lineStyle="solid"
						strokeWidth={1.2}
						speed={1.2}
						bounce={0.5}
					/>
				</div>
				<h1 class="headline" data-node-id="34:22">Master new topics. Clear your confusions.</h1>
				<p class="subhead" data-node-id="34:23">
					Learn something new from scratch, or upload your college or school syllabus and get help where you're stuck.
				</p>
			</div>

			<div class="search-block" data-node-id="34:24">
				<div class="prompt-box" data-node-id="34:25">
					<div class="prompt-input-row" data-node-id="34:26">
						<label class="sr-only" for="landing-prompt">Ask a question</label>
						<input
							id="landing-prompt"
							class="prompt-input"
							type="text"
							placeholder="What topic are you stuck on? Or what do you want to learn?"
							bind:value={prompt}
							oninput={handlePromptInput}
							data-node-id="34:27"
						/>
					</div>

					{#if files.length > 0}
						<div class="attachments" aria-label="Attached files">
							{#each files as file, i (file.name + ':' + file.size + ':' + file.lastModified)}
								<span class="file-chip" title={file.name}>
									<span class="file-chip-name">{fileLabel(file)}</span>
									<button
										type="button"
										class="file-chip-remove"
										aria-label={`Remove ${file.name}`}
										onclick={() => removeFile(i)}
									>
										<svg viewBox="0 0 12 12" width="12" height="12" aria-hidden="true" focusable="false">
											<path d="M2 2l8 8M10 2 2 10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
										</svg>
									</button>
								</span>
							{/each}
						</div>
					{/if}

					<div class="prompt-actions" data-node-id="34:28">
						<div class="prompt-left-actions">
							<button
								type="button"
								class="add-file-btn"
								aria-label="Add files"
								title={loggedIn ? 'Add files' : 'Sign in to add syllabus or notes'}
								onclick={handlePlusClick}
							>
								<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
									<path d="M8 2.5v11M2.5 8h11" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
								</svg>
							</button>
							<input
								bind:this={fileInput}
								class="sr-only"
								type="file"
								multiple
								tabindex="-1"
								aria-hidden="true"
								onchange={handleFilesChange}
							/>
						</div>
						<button
							class="submit-btn"
							type="button"
							data-node-id="34:34"
							aria-label="Submit prompt"
							title={loggedIn ? 'Submit prompt' : 'Sign in to start learning'}
							onclick={handleSubmit}
						>
							<img src="/figma/landing-arrow-up.svg" alt="" width="22" height="22" />
						</button>
					</div>
				</div>

				<div class="starters" data-node-id="34:38">
					<span class="try-asking" data-node-id="34:39">Try asking</span>
					{#each starters as s (s.label)}
						<button
							type="button"
							class={`starter-pill ${s.tone}`}
							onclick={() => handleStarterClick(s.label)}
						>
							<img src={s.icon} alt="" width={s.iconSize} height={s.iconSize} />
							<span>{s.label}</span>
						</button>
					{/each}
				</div>
			</div>
		</div>
	</main>

	<footer class="footer" data-node-id="34:56">
		<div class="footer-inner" data-node-id="34:57">
			<span class="footer-brand" data-node-id="34:58">Gurukul AI</span>
		</div>
	</footer>

	{#if showAuthModal}
		<div class="modal-backdrop" role="presentation" onclick={closeAuthModal}>
			<div
				class="modal"
				role="dialog"
				aria-modal="true"
				aria-labelledby="auth-modal-title"
				tabindex="-1"
				onclick={(e) => e.stopPropagation()}
				onkeydown={(e) => e.key === 'Escape' && closeAuthModal()}
			>
				<div class="modal-icon" aria-hidden="true">
					<svg viewBox="0 0 24 24" width="22" height="22" fill="none">
						<path d="M12 3 20 7.2V12c0 4.8-3.3 7.9-8 9-4.7-1.1-8-4.2-8-9V7.2L12 3Z" stroke="currentColor" stroke-width="1.5" />
						<path d="M9 12.25 11 14.25 15.25 9.75" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
					</svg>
				</div>
				<p class="modal-eyebrow">Sign in required</p>
				<h2 id="auth-modal-title" class="modal-title">Sign in to start learning</h2>
				<p class="modal-copy">
					Create an account to learn new topics, upload your syllabus or notes, and get clear explanations for the parts that confuse you.
				</p>
				<div class="modal-actions">
					<a class="modal-primary" href="/register" onclick={closeAuthModal}>Create account</a>
					<a class="modal-secondary" href="/login" onclick={closeAuthModal}>Sign in</a>
				</div>
				<button type="button" class="modal-close" onclick={closeAuthModal}>Not now</button>
			</div>
		</div>
	{/if}
</div>

<style>
	.page {
		min-height: 100vh;
		background: var(--bg);
		color: var(--hero-text);
		display: flex;
		flex-direction: column;
		align-items: stretch;
		overflow-x: hidden;
	}

	/* Nav */
	.nav {
		height: 84px;
		padding: 0 56px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		flex-shrink: 0;
		width: 100%;
		position: relative;
		z-index: 2;
		background: transparent;
	}
	.page-antigravity {
		position: fixed;
		inset: 0;
		z-index: 0;
		pointer-events: none;
	}
	.nav,
	.hero,
	.footer {
		position: relative;
		z-index: 1;
	}
	.brand {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		text-decoration: none;
	}
	.brand-mark {
		width: 32px;
		height: 32px;
		border-radius: 9999px;
		background: var(--brand-mark-bg);
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}
	.brand-mark img {
		width: 14.4px;
		height: 14.4px;
		filter: var(--brand-mark-fg-filter);
	}
	.brand-name {
		font-size: 20px;
		font-weight: 700;
		line-height: 28px;
		letter-spacing: -0.45px;
		color: var(--hero-text);
		white-space: nowrap;
	}
	.nav-actions {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.sign-in-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		background: var(--accent);
		color: var(--accent-contrast);
		padding: 10px 22px;
		border-radius: 9999px;
		font-size: 14px;
		font-weight: 600;
		line-height: 20px;
		text-decoration: none;
		transition: filter 0.15s ease, transform 0.05s ease;
		white-space: nowrap;
	}
	.sign-in-btn:hover {
		filter: brightness(1.05);
	}
	.sign-in-btn:active {
		transform: translateY(1px);
	}
	.logout-btn {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		padding: 10px 20px;
		border-radius: 9999px;
		border: 1px solid var(--pill-border);
		background: var(--pill-bg);
		color: var(--pill-text);
		font-family: var(--font-sans);
		font-size: 14px;
		font-weight: 600;
		line-height: 20px;
		cursor: pointer;
		white-space: nowrap;
		transition: filter 0.15s ease, transform 0.05s ease;
	}
	.logout-btn:hover {
		filter: brightness(1.04);
	}
	.logout-btn:active {
		transform: translateY(1px);
	}

	/* Hero */
	.hero {
		flex: 1 0 auto;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		padding: 24px 24px 64px;
		position: relative;
		width: 100%;
	}
	.hero-wash {
		position: absolute;
		width: min(1150px, calc(100% - 48px));
		height: 650px;
		left: 50%;
		top: 5px;
		transform: translateX(-50%);
		pointer-events: none;
		z-index: 0;
	}
	.hero-wash-img {
		width: 100%;
		height: 100%;
		display: block;
		opacity: var(--wash-opacity);
		position: relative;
		z-index: 0;
	}
	.hero-antigravity {
		position: absolute;
		inset: 0;
		z-index: 1;
		pointer-events: none;
		mask-image: radial-gradient(ellipse 75% 70% at 50% 45%, black 35%, transparent 100%);
		-webkit-mask-image: radial-gradient(ellipse 75% 70% at 50% 45%, black 35%, transparent 100%);
	}
	.hero-inner {
		position: relative;
		z-index: 1;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 30px;
		width: 100%;
		max-width: 760px;
	}

	/* Intro */
	.intro {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 12px;
		text-align: center;
	}
	.hero-mark-wrap {
		height: 76px;
		width: 384px;
		max-width: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.hero-mark {
		width: 62px;
		height: 62px;
		border-radius: 15500px;
		background: var(--hero-mark-bg);
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.hero-mark img {
		width: 27.9px;
		height: 27.9px;
		filter: var(--hero-mark-fg-filter);
	}
	.eyebrow {
		font-size: 11px;
		font-weight: 600;
		line-height: 16px;
		letter-spacing: 1.35px;
		color: var(--hero-eyebrow);
		text-transform: uppercase;
	}
	.headline-tech {
		width: min(920px, 100%);
		height: 132px;
	}
	.headline {
		font-size: 34px;
		font-weight: 700;
		line-height: 42px;
		letter-spacing: -1.1px;
		color: var(--hero-text);
		text-align: center;
		max-width: 860px;
	}
	.subhead {
		font-size: 17px;
		font-weight: 400;
		line-height: 26px;
		color: var(--hero-muted);
		text-align: center;
		max-width: 760px;
	}

	/* CardSwap showcase */
	.swap-section {
		height: 290px;
		width: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.swap-section :global(.group\/swap) {
		outline: none;
	}

	/* Search block */
	.search-block {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 24px;
		width: 100%;
	}
	.prompt-box {
		width: min(704px, 100%);
		background: var(--prompt-bg);
		border: 1px solid var(--prompt-border);
		border-radius: 24px;
		padding: 14px 16px;
		display: flex;
		flex-direction: column;
		gap: 22px;
		box-shadow: var(--prompt-shadow);
	}
	.prompt-input-row {
		padding-left: 6px;
		padding-top: 4px;
	}
	.prompt-input {
		width: 100%;
		background: transparent;
		border: none;
		outline: none;
		color: var(--prompt-input);
		font-size: 18px;
		line-height: 28px;
		font-weight: 400;
		font-family: var(--font-sans);
		padding: 0;
		min-width: 0;
	}
	.prompt-input::placeholder {
		color: var(--prompt-placeholder);
		opacity: 1;
	}
	.prompt-input:focus {
		outline: none;
	}
	.prompt-actions {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
	}
	.prompt-left-actions {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		min-width: 0;
		flex-wrap: wrap;
	}
	.add-file-btn {
		width: 34px;
		height: 34px;
		border-radius: 11px;
		background: var(--pill-bg);
		border: 1px solid var(--pill-border);
		color: var(--pill-text);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		flex-shrink: 0;
		transition: filter 0.15s ease, transform 0.05s ease, background-color 0.15s ease;
	}
	.add-file-btn:hover {
		filter: brightness(1.12);
	}
	.add-file-btn:active {
		transform: translateY(1px);
	}
	.topic-pill {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		background: var(--pill-bg);
		padding: 8px 10px;
		border-radius: 11px;
		border: 1px solid var(--pill-border);
		color: var(--pill-text);
		font-size: 13px;
		font-weight: 500;
		line-height: 18px;
		flex-shrink: 0;
	}
	.attachments {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		padding: 0 2px;
		margin-top: -4px;
	}
	.file-chip {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		max-width: 100%;
		padding: 6px 8px 6px 10px;
		border-radius: 10px;
		background: var(--file-chip-bg);
		border: 1px solid var(--file-chip-border);
		color: var(--file-chip-text);
		font-size: 12px;
		line-height: 16px;
	}
	.file-chip-name {
		min-width: 0;
		max-width: 260px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.file-chip-remove {
		width: 20px;
		height: 20px;
		border-radius: 6px;
		border: none;
		background: transparent;
		color: var(--file-chip-muted);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		padding: 0;
		flex-shrink: 0;
	}
	.file-chip-remove:hover {
		background: rgba(127, 140, 163, 0.14);
		color: var(--file-chip-text);
	}
	.submit-btn {
		width: 42px;
		height: 42px;
		border-radius: 13px;
		background: var(--accent);
		border: none;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		flex-shrink: 0;
		transition: filter 0.15s ease, transform 0.05s ease;
	}
	.submit-btn:hover {
		filter: brightness(1.05);
	}
	.submit-btn:active {
		transform: translateY(1px);
	}
	.submit-btn img {
		width: 22px;
		height: 22px;
	}

	/* Starters */
	.starters {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 10px;
		flex-wrap: wrap;
	}
	.try-asking {
		font-size: 13px;
		font-weight: 500;
		line-height: 20px;
		color: var(--hero-muted);
		margin-right: 2px;
	}
	.starter-pill {
		display: inline-flex;
		align-items: center;
		gap: 7px;
		padding: 8px 12px;
		border-radius: 22px;
		border: 1px solid var(--pill-border);
		color: var(--chip-text);
		font-size: 13px;
		font-weight: 500;
		line-height: 18px;
		font-family: var(--font-sans);
		cursor: pointer;
		white-space: nowrap;
		transition: filter 0.15s ease, transform 0.05s ease;
	}
	.starter-pill.tone-1 { background: var(--chip-1-bg); }
	.starter-pill.tone-2 { background: var(--chip-2-bg); }
	.starter-pill.tone-3 { background: var(--chip-3-bg); }
	.starter-pill:hover {
		filter: brightness(1.06);
	}
	.starter-pill:active {
		transform: translateY(1px);
	}
	.starter-pill img {
		width: 16px;
		height: 16px;
		flex-shrink: 0;
	}

	/* Footer */
	.footer {
		height: 68px;
		padding: 0 56px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		border-top: 1px solid var(--border);
		flex-shrink: 0;
		width: 100%;
	}
	.footer-brand {
		font-size: 13px;
		font-weight: 500;
		line-height: 20px;
		color: var(--hero-muted);
	}

	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: var(--overlay);
		backdrop-filter: blur(6px);
		-webkit-backdrop-filter: blur(6px);
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 24px;
		z-index: 50;
	}
	.modal {
		width: min(480px, 100%);
		background: var(--modal-bg);
		border: 1px solid var(--modal-border);
		border-radius: 24px;
		box-shadow: 0 20px 60px rgba(0, 0, 0, 0.35);
		padding: 28px 28px 22px;
		color: var(--modal-text);
		text-align: center;
	}
	.modal-icon {
		width: 48px;
		height: 48px;
		margin: 0 auto 14px;
		border-radius: 14px;
		background: var(--modal-icon-bg);
		border: 1px solid var(--modal-border);
		color: var(--accent);
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.modal-eyebrow {
		font-size: 11px;
		line-height: 16px;
		font-weight: 700;
		letter-spacing: 1.1px;
		text-transform: uppercase;
		color: var(--modal-muted);
		margin-bottom: 8px;
	}
	.modal-title {
		font-size: 28px;
		line-height: 36px;
		font-weight: 700;
		letter-spacing: -0.8px;
		color: var(--modal-text);
		margin: 0 0 10px;
	}
	.modal-copy {
		font-size: 15px;
		line-height: 24px;
		color: var(--modal-muted);
		margin: 0 auto;
		max-width: 360px;
	}
	.modal-actions {
		display: flex;
		gap: 10px;
		margin-top: 22px;
	}
	.modal-primary,
	.modal-secondary {
		flex: 1 1 0;
		height: 46px;
		border-radius: 14px;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-size: 14px;
		line-height: 20px;
		font-weight: 600;
		text-decoration: none;
		transition: filter 0.15s ease, transform 0.05s ease, background-color 0.15s ease;
	}
	.modal-primary {
		background: var(--modal-primary-bg);
		color: var(--modal-primary-text);
	}
	.modal-secondary {
		background: var(--modal-secondary-bg);
		color: var(--modal-secondary-text);
		border: 1px solid var(--modal-border);
	}
	.modal-primary:hover,
	.modal-secondary:hover { filter: brightness(1.04); }
	.modal-primary:active,
	.modal-secondary:active { transform: translateY(1px); }
	.modal-close {
		margin-top: 14px;
		background: transparent;
		border: none;
		color: var(--modal-muted);
		font-size: 13px;
		line-height: 20px;
		font-weight: 500;
		font-family: var(--font-sans);
		cursor: pointer;
		padding: 4px 8px;
	}
	.modal-close:hover { color: var(--modal-text); }

	.sr-only {
		position: absolute !important;
		width: 1px;
		height: 1px;
		padding: 0;
		margin: -1px;
		overflow: hidden;
		clip: rect(1px, 1px, 1px, 1px);
		white-space: nowrap;
		border: 0;
	}

@media (max-width: 900px) {
		.headline-tech { height: 96px; }
		.headline { font-size: 30px; line-height: 38px; }
		.swap-section { height: 240px; }
		.hero {
			padding-bottom: 80px;
		}
	}
	@media (max-width: 720px) {
		.nav,
		.footer {
			padding: 0 24px;
		}
		.nav {
			height: 76px;
		}
		.headline-tech { height: 74px; }
		.headline { font-size: 26px; line-height: 34px; letter-spacing: -0.7px; }
		.subhead {
			font-size: 16px;
			line-height: 24px;
		}
		.prompt-box {
			padding: 14px;
		}
		.prompt-input {
			font-size: 16px;
		}
		.hero-wash {
			height: 420px;
			top: 20px;
		}
	}
	@media (max-width: 480px) {
		.nav,
		.footer {
			padding: 0 16px;
		}
		.hero {
			padding: 20px 16px 56px;
		}
		.hero-mark-wrap {
			width: 100%;
			height: 68px;
		}
		.headline-tech { height: 60px; }
		.headline { font-size: 24px; line-height: 32px; }
		.prompt-actions {
			gap: 10px;
		}
		.starters {
			gap: 8px;
		}
		.try-asking {
			width: 100%;
			text-align: center;
		}
	}
</style>
