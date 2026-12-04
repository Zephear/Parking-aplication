ALTER TABLE notification_setting DROP CONSTRAINT notification_setting_channel_check;
UPDATE notification_setting SET channel='push' WHERE channel='sms';
ALTER TABLE notification_setting ADD CONSTRAINT notification_setting_channel_check CHECK(channel IN ('email','push'));
