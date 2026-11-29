"use client";

/**
 * ConfirmDialog: 'Are you sure?' modal used before deleting.
 */

import Modal from "@/components/ui/Modal";
import Button from "@/components/ui/Button";

export default function ConfirmDialog({ open, title, description, confirmLabel, busy, onConfirm, onClose }) {
  return (
    <Modal open={open} onClose={busy ? () => {} : onClose} title={title} description={description} className="max-w-md">
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose} disabled={busy}>
          Cancel
        </Button>
        <Button variant="danger" onClick={onConfirm} loading={busy}>
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}
