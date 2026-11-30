import { useState, useEffect } from "react";
import { apiFetch } from "../api";
import Button from "../components/ui/Button";
import Field from "../components/ui/Field";
import { Select } from "../components/ui/Input";

// Must match UserSettings.RoundingBlock in backend/accounts/models.py: the API
// rejects any other value.
const ROUNDING_OPTIONS = [
	{ value: 1, label: "No rounding" },
	{ value: 5, label: "5 min" },
	{ value: 6, label: "6 min (1/10 h)" },
	{ value: 10, label: "10 min (1/6 h)" },
	{ value: 15, label: "15 min (1/4 h)" },
	{ value: 30, label: "30 min (1/2 h)" },
	{ value: 60, label: "1 h" },
];

export default function SettingsPage() {
	const [roundingMinutes, setRoundingMinutes] = useState(null);
	const [loading, setLoading] = useState(true);
	const [submitting, setSubmitting] = useState(false);
	const [errors, setErrors] = useState({});
	const [saved, setSaved] = useState(false);

	useEffect(() => {
		let ignore = false;
		async function loadSettings() {
			try {
				const settings = await apiFetch("/api/settings/");
				if (!ignore) {
					setRoundingMinutes(settings.rounding_minutes);
				}
			} catch (err) {
				if (!ignore) {
					setErrors({ detail: err.message });
				}
			} finally {
				if (!ignore) {
					setLoading(false);
				}
			}
		}
		loadSettings();
		return () => {
			ignore = true;
		};
	}, []);

	async function handleSubmit(event) {
		event.preventDefault();
		try {
			setSubmitting(true);
			await apiFetch("/api/settings/", {
				method: "PATCH",
				body: { rounding_minutes: roundingMinutes },
			});
			setSaved(true);
			setErrors({});
		} catch (err) {
			if (err.status === 400) {
				setErrors(err.data);
			} else {
				setErrors({ detail: err.data?.detail ?? err.message });
			}
		} finally {
			setSubmitting(false);
		}
	}

	return loading ? (
		<p className="text-sm text-slate-500 dark:text-slate-400">
			Loading ...
		</p>
	) : roundingMinutes === null ? (
		<p className="text-sm text-red-600 dark:text-red-400">
			{errors.detail}
		</p>
	) : (
		<form
			onSubmit={handleSubmit}
			className="flex max-w-md flex-col gap-4 rounded-xl bg-white p-5 shadow-xs ring-1 ring-slate-900/10 dark:bg-slate-900 dark:ring-white/10"
		>
			<h2 className="text-sm font-semibold text-slate-900 dark:text-slate-50">
				Settings
			</h2>
			<Field
				label="Rounding"
				htmlFor="roundingMinutes"
				error={errors.rounding_minutes?.[0]}
			>
				<Select
					id="roundingMinutes"
					value={roundingMinutes}
					onChange={(e) => {
						setRoundingMinutes(Number(e.target.value));
						setSaved(false);
					}}
				>
					{ROUNDING_OPTIONS.map((option) => (
						<option key={option.value} value={option.value}>
							{option.label}
						</option>
					))}
				</Select>
			</Field>
			<p className="text-sm text-slate-500 dark:text-slate-400">
				Applies to sessions stopped from now on. Past entries keep their
				minutes.
			</p>
			<div className="flex items-center gap-3">
				<Button type="submit" disabled={submitting}>
					Save
				</Button>
				{saved && (
					<span className="text-sm text-slate-500 dark:text-slate-400">
						Saved.
					</span>
				)}
			</div>
		</form>
	);
}
