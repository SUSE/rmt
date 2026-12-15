class BackfillSystemsLastSeenAt < ActiveRecord::Migration[8.1]
  # Before announce set last_seen_at, a system that announced and never
  # authenticated again kept last_seen_at NULL. `rmt-cli systems purge`
  # compares last_seen_at with a date, so it never removed such systems.
  # The creation date is the last time these systems contacted RMT.
  def up
    safety_assured do
      execute 'UPDATE systems SET last_seen_at = created_at WHERE last_seen_at IS NULL'
    end
  end

  def down
    # The backfilled rows can not be told apart from real contacts.
  end
end
