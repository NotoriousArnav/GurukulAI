<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { graphqlRequest, REGISTER_MUTATION, type RegisterMutationResult } from '#lib/graphql';
	import { getStoredToken, setAuth } from '#lib/auth';
	import ThemeToggle from '#lib/components/ThemeToggle.svelte';
	import Antigravity from '#lib/components/Antigravity.svelte';
	import { theme } from '#lib/theme';

	let fullName = $state('');
	let email = $state('');
	let password = $state('');
	let confirmPassword = $state('');
	let loading = $state(false);
	let error = $state<string | null>(null);

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		error = null;

		if (password.length < 8) {
			error = 'Password must be at least 8 characters.';
			return;
		}
		if (password !== confirmPassword) {
			error = 'Passwords do not match.';
			return;
		}

		loading = true;
		try {
			const data = await graphqlRequest<RegisterMutationResult>(REGISTER_MUTATION, {
				email: email.trim(),
				password,
				fullName: fullName.trim() || null
			});
			const payload = data.register;
			setAuth(payload.accessToken, {
				id: payload.user.id,
				email: payload.user.email,
				full_name: payload.user.fullName,
				is_active: payload.user.isActive,
				is_superuser: payload.user.isSuperuser
			});
			await goto('/dashboard');
		} catch (e) {
			error = e instanceof Error ? e.message : 'Unable to create account. Please try again.';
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
	<title>Gurukul AI — Create account</title>
</svelte:head>

<div class="page">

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
	<header class="nav">
<a class="brand" href="/" aria-label="Gurukul AI home">
			<span class="brand-mark">
				<img src="/figma/login-mark.svg" alt="" width="14" height="14" />
			</span>
			<span class="brand-name">Gurukul AI</span>
		</a>
		<div class="nav-actions">
			<ThemeToggle />
			<a class="back-home" href="/">
				<img src="/figma/login-back.svg" alt="" width="18" height="18" />
				<span>Back to home</span>
			</a>
		</div>
	</header>

	<main class="content">
		<div class="card">
			<section class="preview" aria-label="Study preview">
				<div class="welcome">
					<p class="eyebrow">BE YOUR OWN LIGHT</p>
					<h1 class="welcome-title">
						<span>Start your</span>
						<span>learning journey.</span>
					</h1>
					<p class="welcome-copy">
						Create an account to save lessons, track progress, and learn with your AI teacher.
					</p>
				</div>
			</section>

			<section class="form-panel" aria-label="Create account form">
				<div class="form-heading">
					<p class="form-title">Create account</p>
					<p class="form-subtitle">Join Gurukul AI and start learning.</p>
				</div>

				<form class="form" onsubmit={handleSubmit}>
					<div class="credentials">
						<div class="field">
							<label class="field-label" for="fullName">Full name <span class="optional">(optional)</span></label>
							<div class="input-wrap">
								<input
									id="fullName"
									name="fullName"
									class="input"
									type="text"
									autocomplete="name"
									placeholder="Your name"
									bind:value={fullName}
								/>
							</div>
						</div>
						<div class="field">
							<label class="field-label" for="email">Email address</label>
							<div class="input-wrap">
								<input
									id="email"
									name="email"
									class="input"
									type="email"
									autocomplete="email"
									placeholder="you@example.com"
									bind:value={email}
									required
								/>
							</div>
						</div>
						<div class="field">
							<label class="field-label" for="password">Password</label>
							<div class="input-wrap">
								<input
									id="password"
									name="password"
									class="input"
									type="password"
									autocomplete="new-password"
									placeholder="At least 8 characters"
									bind:value={password}
									minlength={8}
									required
								/>
							</div>
						</div>
						<div class="field">
							<label class="field-label" for="confirmPassword">Confirm password</label>
							<div class="input-wrap">
								<input
									id="confirmPassword"
									name="confirmPassword"
									class="input"
									type="password"
									autocomplete="new-password"
									placeholder="Re-enter your password"
									bind:value={confirmPassword}
									required
								/>
							</div>
						</div>
					</div>

					{#if error}
						<p class="error" role="alert">{error}</p>
					{/if}

					<div class="actions">
						<button class="submit" type="submit" disabled={loading}>
							<span>{loading ? 'Creating account…' : 'Create account'}</span>
							{#if !loading}
								<img src="/figma/login-forward.svg" alt="" width="18" height="18" />
							{/if}
						</button>
						<p class="alt-link">Already have an account? <a href="/login">Sign in</a></p>
					</div>
				</form>

			</section>
		</div>
	</main>

	<footer class="footer">
		<span class="footer-brand">Gurukul AI</span>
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
