"use client";

/**
 * RecordFormDialog: the add/edit form in a modal. Its fields are generated from the
 * `fields` list in lib/resources.js.
 */

import { useId, useState } from "react";
import Modal from "@/components/ui/Modal";
import Button from "@/components/ui/Button";
import { AlertIcon } from "@/components/ui/Icons";
import { Field, inputClasses } from "@/components/ui/Field";

function buildInitialValues(cfg, record) {
  return Object.fromEntries(cfg.fields.map(({ key }) => [key, String(record?.[key] ?? "")]));
}

function buildPayload(cfg, values) {
  const payload = {};
  for (const field of cfg.fields) {
    const value = values[field.key];
    if (value === undefined || value === "") continue;
    payload[field.key] = field.type === "number" ? Number(value) : value;
  }
  return payload;
}

function RecordForm({ cfg, record, authors, onSubmit, onClose }) {
  const formId = useId();
  const isEdit = Boolean(record);
  const [values, setValues] = useState(() => buildInitialValues(cfg, record));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await onSubmit(buildPayload(cfg, values));
    } catch (caught) {
      setError(caught.message || `Could not save the ${cfg.singular}.`);
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="grid gap-4">
      {cfg.fields.map((field) => {
        const id = `${formId}-${field.key}`;
        const common = {
          id,
          required: field.required,
          value: values[field.key],
          onChange: (event) => setValues((old) => ({ ...old, [field.key]: event.target.value })),
          className: inputClasses,
        };

        // Author picker for books; falls back to a numeric ID if authors didn't load.
        if (field.relation === "authors" && authors.length > 0) {
          return (
            <Field key={field.key} label={field.label} htmlFor={id}>
              <select {...common}>
                <option value="">Select an author</option>
                {authors.map((author) => (
                  <option key={author.id} value={author.id}>
                    {author.name} (#{author.id})
                  </option>
                ))}
              </select>
            </Field>
          );
        }

        return (
          <Field
            key={field.key}
            label={field.label}
            htmlFor={id}
            hint={field.relation ? "Enter the numeric author ID." : undefined}
          >
            <input
              {...common}
              type={field.type || "text"}
              min={field.min}
              step={field.step}
              minLength={field.minLength}
              maxLength={field.maxLength}
              placeholder={field.placeholder}
              autoComplete="off"
            />
          </Field>
        );
      })}

      {error ? (
        <p role="alert" className="flex animate-fade-in items-start gap-2 rounded-lg bg-danger-soft p-3 text-sm text-danger">
          <AlertIcon className="mt-0.5 size-4 shrink-0" />
          <span className="break-words">{error}</span>
        </p>
      ) : null}

      <div className="mt-1 flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" loading={saving}>
          {isEdit ? "Save changes" : `Add ${cfg.singular}`}
        </Button>
      </div>
    </form>
  );
}

export default function RecordFormDialog({ open, cfg, record, authors, onSubmit, onClose }) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={record ? `Edit ${cfg.singular}` : `Add ${cfg.singular}`}
      description={record ? `Update the details for this ${cfg.singular}.` : `Fill in the details for the new ${cfg.singular}.`}
    >
      <RecordForm cfg={cfg} record={record} authors={authors} onSubmit={onSubmit} onClose={onClose} />
    </Modal>
  );
}
