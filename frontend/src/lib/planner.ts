import { graphqlRequest } from './graphql';
import { getStoredToken } from './auth';

export type JobStatus = 'QUEUED' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
export type LessonStatus = 'NOT_STARTED' | 'IN_PROGRESS' | 'COMPLETED';

export type PlanOptions = {
	level: 'beginner' | 'intermediate' | 'advanced';
	timeMinutes: number;
	language: string;
	style: string;
	teacher?: string | null;
};

export type MaterialRef = {
	id?: string | null;
	key: string;
	filename?: string | null;
	contentType?: string | null;
	size?: number | null;
};

export type StudyMaterial = {
	id: string;
	key: string;
	filename: string;
	contentType?: string | null;
	size?: number | null;
	status: string;
	chapters: string[];
	createdAt: string;
};

export type PlannerJobSummary = {
	id: string;
	status: JobStatus;
	stage: string;
	stageDetail?: string | null;
	progressPercent: number;
	title: string;
	prompt: string;
	lessonCount: number;
	quizSetCount: number;
	options: PlanOptions;
	materials: MaterialRef[];
	error?: string | null;
	createdAt: string;
	startedAt?: string | null;
	finishedAt?: string | null;
	updatedAt?: string | null;
};

export type QuizQuestion = {
	id: string;
	question: string;
	options: string[];
};

export type QuizSet = {
	setNumber: number;
	questionCount: number;
	questions: QuizQuestion[];
};

export type LessonProgress = {
	jobId: string;
	lessonOrder: number;
	status: LessonStatus;
	timeSpentSeconds: number;
	positionSeconds: number;
	updatedAt: string;
};

export type PodcastTurn = {
	speaker: string;
	text: string;
};

export type LessonPodcast = {
	jobId: string;
	lessonOrder: number;
	status: 'NOT_REQUESTED' | 'QUEUED' | 'PROCESSING' | 'COMPLETED' | 'FAILED' | string;
	stage: string;
	stageDetail?: string | null;
	audioUrl?: string | null;
	mimeType?: string | null;
	durationSeconds?: number | null;
	etaSeconds?: number | null;
	transcript: PodcastTurn[];
	error?: string | null;
	updatedAt?: string | null;
};

export type Lesson = {
	order: number;
	title: string;
	summary: string;
	objectives: string[];
	durationMinutes: number;
	markdown: string;
	quizSets: QuizSet[];
	progress?: LessonProgress | null;
	bestScore?: number | null;
	podcast?: LessonPodcast | null;
};

export type PlannerJobDetail = {
	job: PlannerJobSummary;
	syllabusTitle: string;
	syllabusOverview: string;
	totalMinutes: number;
	lessons: Lesson[];
};

export type QuizQuestionResult = {
	questionId: string;
	selectedIndex: number;
	correctIndex: number;
	isCorrect: boolean;
	explanation: string;
};

export type QuizAttempt = {
	id: string;
	jobId: string;
	lessonOrder: number;
	setNumber: number;
	score: number;
	total: number;
	results: QuizQuestionResult[];
	createdAt: string;
};

export type LearningStats = {
	lessonsCompleted: number;
	quizzesTaken: number;
	averageScore: number;
	minutesLearned: number;
	streakDays: number;
};

export type DashboardSummary = {
	activeJob?: PlannerJobSummary | null;
	continueLearning?: LessonProgress | null;
	recentJobs: PlannerJobSummary[];
	stats: LearningStats;
};

const JOB_FIELDS = `
	id
	status
	stage
	stageDetail
	progressPercent
	title
	prompt
	lessonCount
	quizSetCount
	options { level timeMinutes language style teacher }
	materials { id key filename contentType size }
	error
	createdAt
	startedAt
	finishedAt
	updatedAt
`;

const LESSON_FIELDS = `
	order
	title
	summary
	objectives
	durationMinutes
	progress { jobId lessonOrder status timeSpentSeconds positionSeconds updatedAt }
	bestScore
`;

const ATTEMPT_FIELDS = `
	id
	jobId
	lessonOrder
	setNumber
	score
	total
	results { questionId selectedIndex correctIndex isCorrect explanation }
	createdAt
`;

export type CreateJobInput = {
	prompt: string;
	materialIds: string[];
	options: PlanOptions;
};

export async function createPresignedUpload(filename: string, contentType: string) {
	return graphqlRequest<{
		createPresignedUpload: {
			bucket: string;
			key: string;
			uploadUrl: string;
			expiresIn: number;
			contentType: string;
		};
	}>(
		`mutation($filename: String!, $contentType: String) {
			createPresignedUpload(filename: $filename, contentType: $contentType) {
				bucket key uploadUrl expiresIn contentType
			}
		}`,
		{ filename, contentType }
	);
}

export async function uploadStudyMaterial(file: File): Promise<StudyMaterial> {
	const contentType = file.type || 'application/octet-stream';
	const presigned = await createPresignedUpload(file.name, contentType);
	const put = await fetch(presigned.createPresignedUpload.uploadUrl, {
		method: 'PUT',
		headers: { 'content-type': contentType },
		body: file
	});
	if (!put.ok) {
		throw new Error(`Upload failed for ${file.name} (${put.status})`);
	}

	const data = await graphqlRequest<{ registerStudyMaterial: StudyMaterial }>(
		`mutation($key: String!) {
			registerStudyMaterial(key: $key) {
				id key filename contentType size status chapters createdAt
			}
		}`,
		{ key: presigned.createPresignedUpload.key }
	);
	return data.registerStudyMaterial;
}

export async function listStudyMaterials(): Promise<StudyMaterial[]> {
	const data = await graphqlRequest<{ studyMaterials: StudyMaterial[] }>(
		`query {
			studyMaterials { id key filename contentType size status chapters createdAt }
		}`
	);
	return data.studyMaterials;
}

export async function deleteStudyMaterial(id: string): Promise<boolean> {
	const data = await graphqlRequest<{ deleteStudyMaterial: boolean }>(
		`mutation($id: String!) { deleteStudyMaterial(id: $id) }`,
		{ id }
	);
	return data.deleteStudyMaterial;
}

export async function createPlannerJob(input: CreateJobInput): Promise<PlannerJobSummary> {
	const data = await graphqlRequest<{ createPlannerJob: PlannerJobSummary }>(
		`mutation($prompt: String!, $materialIds: [String!]!, $options: PlanOptionsInput!) {
			createPlannerJob(prompt: $prompt, materialIds: $materialIds, options: $options) {
				${JOB_FIELDS}
			}
		}`,
		{
			prompt: input.prompt,
			materialIds: input.materialIds,
			options: input.options
		}
	);
	return data.createPlannerJob;
}

export async function listPlannerJobs(status?: JobStatus): Promise<PlannerJobSummary[]> {
	const data = await graphqlRequest<{ plannerJobs: PlannerJobSummary[] }>(
		`query($status: JobStatus) {
			plannerJobs(status: $status) { ${JOB_FIELDS} }
		}`,
		{ status: status ?? null }
	);
	return data.plannerJobs;
}

export async function getPlannerJob(id: string): Promise<PlannerJobDetail | null> {
	const data = await graphqlRequest<{ plannerJob: PlannerJobDetail | null }>(
		`query($id: String!) {
			plannerJob(id: $id) {
				job { ${JOB_FIELDS} }
				syllabusTitle
				syllabusOverview
				totalMinutes
				lessons {
					${LESSON_FIELDS}
					markdown
					quizSets {
						setNumber
						questionCount
						questions { id question options }
					}
					podcast {
						jobId
						lessonOrder
						status
						stage
						stageDetail
						audioUrl
						mimeType
						durationSeconds
						etaSeconds
						transcript { speaker text }
						error
						updatedAt
					}
				}
			}
		}`,
		{ id }
	);
	return data.plannerJob;
}

export async function submitQuizAttempt(
	jobId: string,
	lessonOrder: number,
	setNumber: number,
	answers: number[]
): Promise<QuizAttempt> {
	const data = await graphqlRequest<{ submitQuizAttempt: QuizAttempt }>(
		`mutation($jobId: String!, $lessonOrder: Int!, $setNumber: Int!, $answers: [Int!]!) {
			submitQuizAttempt(
				jobId: $jobId
				lessonOrder: $lessonOrder
				setNumber: $setNumber
				answers: $answers
			) { ${ATTEMPT_FIELDS} }
		}`,
		{ jobId, lessonOrder, setNumber, answers }
	);
	return data.submitQuizAttempt;
}

export type DoubtMessage = {
	id: string;
	jobId: string;
	lessonOrder: number;
	role: 'user' | 'assistant';
	content: string;
	createdAt: string;
};

export type DoubtExchange = {
	question: DoubtMessage;
	answer: DoubtMessage;
};

const DOUBT_FIELDS = `
	id
	jobId
	lessonOrder
	role
	content
	createdAt
`;

export async function listDoubtMessages(
	jobId: string,
	lessonOrder: number,
	limit = 60
): Promise<DoubtMessage[]> {
	const data = await graphqlRequest<{ doubtMessages: DoubtMessage[] }>(
		`query($jobId: String!, $lessonOrder: Int!, $limit: Int) {
			doubtMessages(jobId: $jobId, lessonOrder: $lessonOrder, limit: $limit) {
				${DOUBT_FIELDS}
			}
		}`,
		{ jobId, lessonOrder, limit }
	);
	return data.doubtMessages;
}

export async function askDoubt(
	jobId: string,
	lessonOrder: number,
	question: string
): Promise<DoubtExchange> {
	const data = await graphqlRequest<{ askDoubt: DoubtExchange }>(
		`mutation($jobId: String!, $lessonOrder: Int!, $question: String!) {
			askDoubt(jobId: $jobId, lessonOrder: $lessonOrder, question: $question) {
				question { ${DOUBT_FIELDS} }
				answer { ${DOUBT_FIELDS} }
			}
		}`,
		{ jobId, lessonOrder, question }
	);
	return data.askDoubt;
}

export async function updateLessonProgress(
	jobId: string,
	lessonOrder: number,
	status: LessonStatus,
	timeSpentSeconds = 0,
	positionSeconds = 0
): Promise<LessonProgress> {
	const data = await graphqlRequest<{ updateLessonProgress: LessonProgress }>(
		`mutation(
			$jobId: String!
			$lessonOrder: Int!
			$status: LessonStatus!
			$timeSpentSeconds: Int!
			$positionSeconds: Int!
		) {
			updateLessonProgress(
				jobId: $jobId
				lessonOrder: $lessonOrder
				status: $status
				timeSpentSeconds: $timeSpentSeconds
				positionSeconds: $positionSeconds
			) {
				jobId lessonOrder status timeSpentSeconds positionSeconds updatedAt
			}
		}`,
		{ jobId, lessonOrder, status, timeSpentSeconds, positionSeconds }
	);
	return data.updateLessonProgress;
}

export async function generateLessonPodcast(
	jobId: string,
	lessonOrder: number
): Promise<LessonPodcast> {
	const data = await graphqlRequest<{ generateLessonPodcast: LessonPodcast }>(
		`mutation($jobId: String!, $lessonOrder: Int!) {
			generateLessonPodcast(jobId: $jobId, lessonOrder: $lessonOrder) {
				jobId
				lessonOrder
				status
				stage
				stageDetail
				audioUrl
				mimeType
				durationSeconds
				etaSeconds
				transcript { speaker text }
				error
				updatedAt
			}
		}`,
		{ jobId, lessonOrder }
	);
	return data.generateLessonPodcast;
}

export async function listQuizAttempts(jobId?: string): Promise<QuizAttempt[]> {
	const data = await graphqlRequest<{ quizAttempts: QuizAttempt[] }>(
		`query($jobId: String) {
			quizAttempts(jobId: $jobId) { ${ATTEMPT_FIELDS} }
		}`,
		{ jobId: jobId ?? null }
	);
	return data.quizAttempts;
}

export async function getDashboardSummary(): Promise<DashboardSummary> {
	const data = await graphqlRequest<{ dashboardSummary: DashboardSummary }>(
		`query {
			dashboardSummary {
				activeJob { ${JOB_FIELDS} }
				continueLearning { jobId lessonOrder status timeSpentSeconds positionSeconds updatedAt }
				recentJobs { ${JOB_FIELDS} }
				stats { lessonsCompleted quizzesTaken averageScore minutesLearned streakDays }
			}
		}`
	);
	return data.dashboardSummary;
}

export function isAuthenticated(): boolean {
	return !!getStoredToken();
}

export function formatMinutes(seconds: number): string {
	const minutes = Math.round(seconds / 60);
	if (minutes < 60) return `${minutes} min`;
	const hours = Math.floor(minutes / 60);
	const rest = minutes % 60;
	return rest ? `${hours}h ${rest}m` : `${hours}h`;
}

export function formatDate(value?: string | null): string {
	if (!value) return '—';
	const date = new Date(value);
	if (Number.isNaN(date.getTime())) return '—';
	return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}
