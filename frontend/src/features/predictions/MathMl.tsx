import type { ReactNode } from "react";

import styles from "./ModelRecordPage.module.css";

/*
 * The few MathML elements the formulas use (ADR 0059). Browsers lay MathML out
 * themselves, so no formula library is loaded; React's types leave it out.
 */
type MathProps = { children?: ReactNode };

declare module "react" {
  // eslint-disable-next-line @typescript-eslint/no-namespace -- how React's own JSX types are extended
  namespace JSX {
    interface IntrinsicElements {
      math: MathProps & { display?: "block" };
      mi: MathProps & { mathvariant?: "normal" };
      mn: MathProps;
      mo: MathProps & { stretchy?: "true" | "false" };
      mtext: MathProps;
      mrow: MathProps;
      mfrac: MathProps;
      msup: MathProps;
      msub: MathProps;
      msubsup: MathProps;
      munder: MathProps;
      mover: MathProps & { accent?: "true" };
    }
  }
}

/** A formula in its own sideways-scrolling region, named by its title. */
export function Formula({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className={styles.formula}>
      <p className={styles.formulaTitle}>{title}</p>
      <div
        className={styles.formulaScroll}
        role="region"
        aria-label={title}
        tabIndex={0}
      >
        <math display="block">{children}</math>
      </div>
    </div>
  );
}

/** A variable, with an optional subscript and superscript. */
export function V({
  children,
  sub,
  sup,
}: {
  children: ReactNode;
  sub?: ReactNode;
  sup?: ReactNode;
}) {
  const base = <mi>{children}</mi>;
  if (sub !== undefined && sup !== undefined)
    return (
      <msubsup>
        {base}
        <mrow>{sub}</mrow>
        <mrow>{sup}</mrow>
      </msubsup>
    );
  if (sub !== undefined)
    return (
      <msub>
        {base}
        <mrow>{sub}</mrow>
      </msub>
    );
  if (sup !== undefined)
    return (
      <msup>
        {base}
        <mrow>{sup}</mrow>
      </msup>
    );
  return base;
}

export function Frac({ over, under }: { over: ReactNode; under: ReactNode }) {
  return (
    <mfrac>
      <mrow>{over}</mrow>
      <mrow>{under}</mrow>
    </mfrac>
  );
}

/** A big operator (a sum, a maximum) over what is written under it. */
export function Over({
  operator = "∑",
  under,
}: {
  operator?: string;
  under: ReactNode;
}) {
  return (
    <munder>
      <mo>{operator}</mo>
      <mrow>{under}</mrow>
    </munder>
  );
}

export function Bar({ children }: { children: ReactNode }) {
  return (
    <mover accent="true">
      <mrow>{children}</mrow>
      <mo stretchy="false">¯</mo>
    </mover>
  );
}
