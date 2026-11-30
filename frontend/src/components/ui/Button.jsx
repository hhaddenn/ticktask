import { buttonClasses } from "./buttonClasses";

export default function Button({
	variant = "primary",
	type = "button",
	children,
	...props
}) {
	return (
		<button type={type} className={buttonClasses(variant)} {...props}>
			{children}
		</button>
	);
}
