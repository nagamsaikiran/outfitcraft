"use client";

import { useRef } from "react";

type PhotoButtonProps = {
  label: string;
  className: string;
  disabled?: boolean;
  onChoose: (file: File) => void;
};

/** Lets someone choose or take one photo. */
export function PhotoButton(props: PhotoButtonProps) {
  const { label, className, disabled, onChoose } = props;
  const picker = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={picker}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        hidden
        aria-label={label}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) onChoose(file);
        }}
      />
      <button
        type="button"
        disabled={disabled}
        onClick={() => picker.current?.click()}
        className={className}
      >
        {label}
      </button>
    </>
  );
}
