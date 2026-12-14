<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { graphqlRequest, LOGIN_MUTATION, type LoginMutationResult } from '#lib/graphql';
	import { getStoredToken, setAuth } from '#lib/auth';
	import ThemeToggle from '#lib/components/ThemeToggle.svelte';
	import Antigravity from '#lib/components/Antigravity.svelte';
	import { theme } from '#lib/theme';

	let email = $state('');
	let password = $state('');
	let loading = $state(false);
	let error = $state<string | null>(null);

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		error = null;
		loading = true;
		try {
			const data = await graphqlRequest<LoginMutationResult>(LOGIN_MUTATION, {
				email: email.trim(),
				password
			});
			const payload = data.login;
			setAuth(payload.accessToken, {
				id: payload.user.id,
				email: payload.user.email,
				full_name: payload.user.fullName,
				is_active: payload.user.isActive,
				is_superuser: payload.user.isSuperuser
			});
			await goto('/dashboard');
		} catch (e) {
			error = e instanceof Error ? e.message : 'Unable to sign in. Please try again.';
		} finally {
			loading = false;
		}
	}

	onMount(() => {
		if (getStoredToken()) {
			goto('/dashboard', { replaceState: true });
		}
	});
</script>

<svelte:head>
	<title>Gurukul AI — Sign in</title>
</svelte:head>

<div class="page" data-node-id="24:88">

	<div class="page-antigravity" aria-hidden="true">
		<Antigravity
			colors={$theme === 'dark' ? ['#b6cbff', '#8fb0ff', '#dce8f5'] : ['#2a3550', '#6b7ea8', '#b6cbff']}
			count={900}
			magnetRadius={9}
			ringRadius={7}
			particleSize={0.75}
			fieldStrength={10}
			ambient={0.28}
			autoAnimate={true}
			lightMode={$theme !== 'dark'}
			opacity={$theme === 'dark' ? 0.85 : 0.6}
		/>
	</div>
	<header class="nav" data-node-id="24:89">
<a class="brand" href="/" data-node-id="24:93" aria-label="Gurukul AI home">
			<span class="brand-mark" data-node-id="24:94">
				<img src="/figma/login-mark.svg" alt="" width="14" height="14" />
			</span>
			<span class="brand-name" data-node-id="24:97">Gurukul AI</span>
		</a>
		<div class="nav-actions">
			<ThemeToggle />
			<a class="back-home" href="/" data-node-id="24:98">
				<img src="/figma/login-back.svg" alt="" width="18" height="18" data-node-id="24:99" />
				<span data-node-id="24:102">Back to home</span>
			</a>
		</div>
	</header>

	<main class="content" data-node-id="24:90">
		<div class="card" data-node-id="24:104">
			<section class="preview" data-node-id="24:105" aria-label="Study preview">
				<div class="welcome" data-node-id="24:106">
					<p class="eyebrow" data-node-id="24:107">आत्मा दीपो भव</p>
					<h1 class="welcome-title" data-node-id="24:108">
						<span>Study Anything</span>
						<span>Anytime, Anywhere</span>
					</h1>
					<p class="welcome-copy" data-node-id="24:109">
						Find your saved lessons and continue learning at your own pace.
					</p>
				</div>
			</section>

			<section class="form-panel" data-node-id="24:114" aria-label="Sign in form">
				<div class="form-heading" data-node-id="24:115">
					<p class="form-title" data-node-id="24:116">Sign in</p>
					<p class="form-subtitle" data-node-id="24:117">Welcome back to Gurukul AI.</p>
				</div>

				<form class="form" onsubmit={handleSubmit}>
					<div class="credentials" data-node-id="24:118">
						<div class="field" data-node-id="24:119">
							<label class="field-label" for="email" data-node-id="24:120">Email address</label>
							<div class="input-wrap" data-node-id="24:121">
								<input
									id="email"
									name="email"
									class="input"
									type="email"
									autocomplete="email"
									placeholder="you@example.com"
									bind:value={email}
									required
									data-node-id="24:122"
								/>
							</div>
						</div>
						<div class="field" data-node-id="24:123">
							<label class="field-label" for="password" data-node-id="24:124">Password</label>
							<div class="input-wrap" data-node-id="24:125">
								<input
									id="password"
									name="password"
									class="input"
									type="password"
									autocomplete="current-password"
									placeholder="Enter your password"
									bind:value={password}
									required
									data-node-id="24:126"
								/>
							</div>
						</div>
					</div>

					{#if error}
						<p class="error" role="alert">{error}</p>
					{/if}

					<div class="actions" data-node-id="24:127">
						<button class="submit" type="submit" disabled={loading} data-node-id="24:128">
							<span data-node-id="24:129">{loading ? 'Signing in…' : 'Sign in'}</span>
							{#if !loading}
								<img src="/figma/login-forward.svg" alt="" width="18" height="18" data-node-id="24:130" />
							{/if}
						</button>
						<p class="alt-link">New to Gurukul AI? <a href="/register">Create an account</a></p>
					</div>
				</form>

			</section>
		</div>
	</main>

	<footer class="footer" data-node-id="24:91">
		<span class="footer-brand" data-node-id="24:103">Gurukul AI</span>
	</footer>
</div>

<style>
	.page { min-height: 100vh; background: var(--bg); color: var(--text); display: flex; flex-direction: column; overflow-x: hidden; position: relative; }
	.page-antigravity { position: fixed; inset: 0; z-index: 0; pointer-events: none; }
	.nav { height: 84px; padding: 0 56px; display: flex; align-items: center; justify-content: space-between; flex-shrink: 0; width: 100%; position: relative; z-index: 2; background: transparent; }
	
	.brand { display: inline-flex; align-items: center; gap: 10px; text-decoration: none; color: inherit; }
	.brand-mark { width: 32px; height: 32px; border-radius: 9999px; background: var(--text); display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
	.brand-mark img { width: 14.4px; height: 14.4px; filter: brightness(0) saturate(100%) invert(93%) sepia(11%) saturate(348%) hue-rotate(186deg) brightness(103%) contrast(96%); }
	:global(html[data-theme='dark']) .brand-mark img { filter: none; }
	:global(html[data-theme='dark']) .brand-mark { background: var(--accent); }
	.brand-name { font-size: 20px; font-weight: 700; line-height: 28px; letter-spacing: -0.45px; color: var(--text); white-space: nowrap; }
	.nav-actions { display: inline-flex; align-items: center; gap: 10px; }
	.back-home { display: inline-flex; align-items: center; gap: 8px; padding: 10px 15px; background: var(--bg-surface); border: 1px solid var(--border); border-radius: 24px; color: var(--text); font-size: 13px; line-height: 20px; font-weight: 600; text-decoration: none; transition: background-color 0.15s ease; }
	.back-home:hover { background: var(--bg-surface-2); }
	.content { flex: 1 0 0; min-height: 0; display: flex; align-items: center; justify-content: center; padding: 24px 24px 40px; position: relative; z-index: 1; }
	.card { width: min(944px, 100%); background: var(--bg-surface); border: 1px solid var(--border); border-radius: 28px; box-shadow: var(--shadow); display: flex; align-items: stretch; overflow: hidden; }
	.preview { width: 440px; flex-shrink: 0; background: var(--bg-soft); padding: 40px 42px; display: flex; flex-direction: column; justify-content: center; gap: 28px; align-self: stretch; }
	.welcome { display: flex; flex-direction: column; gap: 10px; }
	.eyebrow { font-size: 11px; font-weight: 700; line-height: 18px; letter-spacing: 1.2px; color: var(--text-muted); text-transform: uppercase; }
	.welcome-title { margin: 0; font-size: 40px; line-height: 46px; font-weight: 700; letter-spacing: -1.25px; color: var(--text); display: flex; flex-direction: column; }
	.welcome-copy { font-size: 15px; line-height: 24px; font-weight: 400; color: var(--text-muted); max-width: 340px; }
	.form-panel { flex: 1 1 0; min-width: 0; min-height: 508px; padding: 40px 48px; display: flex; flex-direction: column; justify-content: center; gap: 22px; }
	.form-heading { display: flex; flex-direction: column; gap: 6px; }
	.form-title { font-size: 36px; line-height: 44px; font-weight: 700; letter-spacing: -0.9px; color: var(--text); margin: 0; }
	.form-subtitle { font-size: 15px; line-height: 24px; font-weight: 400; color: var(--text-muted); margin: 0; }
	.form { display: flex; flex-direction: column; gap: 22px; }
	.credentials { display: flex; flex-direction: column; gap: 16px; }
	.field { display: flex; flex-direction: column; gap: 7px; }
	.field-label { font-size: 13px; line-height: 20px; font-weight: 600; color: var(--text); }
	.input-wrap { background: var(--input-bg); border: 1px solid var(--input-border); border-radius: 12px; height: 50px; display: flex; align-items: center; padding: 0 14px; transition: border-color 0.15s ease, box-shadow 0.15s ease; }
	.input-wrap:focus-within { border-color: var(--accent); box-shadow: 0 0 0 3px var(--focus-ring); }
	.input { width: 100%; min-width: 0; border: none; outline: none; background: transparent; font-size: 14px; line-height: 20px; font-weight: 500; color: var(--text); padding: 0; }
	.input::placeholder { color: var(--text-subtle); }
	.error { margin: -6px 0 0; font-size: 13px; line-height: 20px; color: var(--danger); background: var(--danger-bg); border: 1px solid var(--danger-border); padding: 10px 12px; border-radius: 10px; }
	.actions { display: flex; flex-direction: column; gap: 10px; }
	.submit { height: 48px; width: 100%; border: none; border-radius: 24px; background: var(--primary-btn); color: var(--primary-btn-text); display: inline-flex; align-items: center; justify-content: center; gap: 10px; font-size: 14px; line-height: 20px; font-weight: 600; font-family: var(--font-sans); cursor: pointer; transition: filter 0.15s ease, transform 0.05s ease, opacity 0.15s ease; }
	.submit:hover:not(:disabled) { filter: brightness(1.08); }
	.submit:active:not(:disabled) { transform: translateY(1px); }
	.submit:disabled { opacity: 0.72; cursor: default; }
	.submit img { display: block; filter: brightness(0) invert(1); }
	:global(html[data-theme='dark']) .submit img { filter: none; }
	.alt-link { font-size: 13px; line-height: 20px; font-weight: 500; color: var(--text-muted); text-align: center; margin: 0; }
	.alt-link a { color: var(--link); font-weight: 700; text-decoration: underline; text-underline-offset: 2px; }
	.footer { height: 68px; padding: 0 56px; display: flex; align-items: center; justify-content: space-between; border-top: 1px solid var(--border); flex-shrink: 0; position: relative; z-index: 1; background: transparent; }
	.footer-brand { font-size: 13px; line-height: 20px; font-weight: 500; color: var(--text-muted); }
	@media (max-width: 980px) { .card { flex-direction: column; max-width: 560px; } .preview { width: 100%; padding: 32px 28px; } .form-panel { min-height: 0; padding: 32px 28px; } }
	@media (max-width: 720px) { .nav, .footer { padding: 0 24px; } .nav { height: 76px; } .welcome-title { font-size: 34px; line-height: 40px; } .form-title { font-size: 32px; line-height: 40px; } }
	@media (max-width: 520px) { .nav, .footer { padding: 0 16px; } .content { padding: 16px 16px 28px; } .preview, .form-panel { padding: 24px 20px; } .back-home span { display: none; } .back-home { padding: 10px; width: 40px; height: 40px; justify-content: center; } .nav-actions { gap: 8px; } }
</style>
