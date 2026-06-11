CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS contacts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE NOT NULL,
  name VARCHAR(255),
  company VARCHAR(255),
  status VARCHAR(20) DEFAULT 'Active',
  account_value NUMERIC(12,2) DEFAULT 0,
  churn_risk_score FLOAT DEFAULT 0.0,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  last_contact_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX IF NOT EXISTS idx_contacts_email ON contacts(email);

CREATE TABLE IF NOT EXISTS threads (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  thread_id VARCHAR(255) UNIQUE NOT NULL,
  subject TEXT,
  sender_email VARCHAR(255) REFERENCES contacts(email) ON DELETE CASCADE NOT NULL,
  first_seen_at TIMESTAMP WITH TIME ZONE NOT NULL,
  last_updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
  status VARCHAR(20) DEFAULT 'Open',
  assigned_to VARCHAR(255)
);

CREATE INDEX IF NOT EXISTS idx_threads_sender_email ON threads(sender_email);
CREATE INDEX IF NOT EXISTS idx_threads_last_updated ON threads(last_updated_at DESC);

CREATE TABLE IF NOT EXISTS emails (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  thread_id UUID REFERENCES threads(id) ON DELETE CASCADE NOT NULL,
  message_id VARCHAR(500) UNIQUE NOT NULL,
  sender VARCHAR(255) NOT NULL,
  subject TEXT,
  body TEXT,
  timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
  sentiment_score FLOAT,
  category VARCHAR(50),
  urgency VARCHAR(20),
  requires_human BOOLEAN,
  confidence FLOAT,
  raw_entities JSONB DEFAULT '{}',
  status VARCHAR(20) DEFAULT 'Received'
);

CREATE INDEX IF NOT EXISTS idx_emails_thread_id ON emails(thread_id);
CREATE INDEX IF NOT EXISTS idx_emails_sender_timestamp ON emails(sender, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_emails_timestamp ON emails(timestamp DESC);

CREATE TABLE IF NOT EXISTS actions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email_id UUID REFERENCES emails(id) ON DELETE CASCADE NOT NULL,
  agent_reasoning_log JSONB,
  action_type VARCHAR(30),
  proposed_content TEXT,
  is_approved BOOLEAN DEFAULT FALSE,
  approved_by VARCHAR(255),
  executed_at TIMESTAMP WITH TIME ZONE,
  escalation_priority VARCHAR(10) DEFAULT 'High',
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_actions_email_id ON actions(email_id);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_doc VARCHAR(100) NOT NULL,
  chunk_text TEXT NOT NULL,
  embedding JSONB,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_knowledge_chunks_source_doc ON knowledge_chunks(source_doc);

CREATE TABLE IF NOT EXISTS web_intelligence_cache (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_url VARCHAR(500) NOT NULL,
  target_entity VARCHAR(255) NOT NULL,
  scraped_data JSONB,
  scraped_at TIMESTAMP WITH TIME ZONE,
  expires_at TIMESTAMP WITH TIME ZONE
);

CREATE TABLE IF NOT EXISTS audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  entity_type VARCHAR(50),
  entity_id UUID,
  action VARCHAR(50),
  performed_by VARCHAR(255),
  timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
  diff JSONB
);
