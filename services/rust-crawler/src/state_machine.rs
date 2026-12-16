//! State machine deterministik untuk alur akuisisi langsung, fallback, dan browser bridge.

use serde::{Deserialize, Serialize};

/// Status operasional setiap job akuisisi regulasi.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub enum JobState {
    QueuedDirect,
    RunningDirect,
    FallbackBpk,
    FallbackJdihn,
    QueuedBrowser,
    RunningBrowser,
    Completed,
    FailedTerminal,
}

/// Event pemicu transisi state pada `crawl:job:{job_id}`.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum TransitionEvent {
    ClaimedDirect,
    DirectSucceeded { sha256: String },
    CloudflareChallenge { status: u16, tag: String },
    TransientHttpError { status: u16 },
    FallbackBpkSucceeded { sha256: String },
    FallbackBpkMissed { reason: String },
    FallbackJdihnSucceeded { sha256: String },
    FallbackJdihnMissed { reason: String },
    EnqueuedBrowser,
    ClaimedBrowser,
    BrowserSucceeded { sha256: String },
    BrowserFailed { reason: String },
}

/// Menghitung state berikutnya secara deterministik berdasarkan state saat ini dan event.
#[must_use]
pub fn next_state(
    current: &JobState,
    event: &TransitionEvent,
    require_authoritative_region: bool,
) -> JobState {
    match (current, event) {
        (JobState::QueuedDirect, TransitionEvent::ClaimedDirect) => JobState::RunningDirect,
        (JobState::RunningDirect, TransitionEvent::DirectSucceeded { .. }) => JobState::Completed,
        (JobState::RunningDirect, TransitionEvent::CloudflareChallenge { .. }) => {
            if require_authoritative_region {
                JobState::QueuedBrowser
            } else {
                JobState::FallbackBpk
            }
        }
        (JobState::RunningDirect, TransitionEvent::TransientHttpError { .. }) => {
            JobState::FallbackBpk
        }
        (JobState::FallbackBpk, TransitionEvent::FallbackBpkSucceeded { .. }) => {
            JobState::Completed
        }
        (JobState::FallbackBpk, TransitionEvent::FallbackBpkMissed { .. }) => {
            JobState::FallbackJdihn
        }
        (JobState::FallbackJdihn, TransitionEvent::FallbackJdihnSucceeded { .. }) => {
            JobState::Completed
        }
        (JobState::FallbackJdihn, TransitionEvent::FallbackJdihnMissed { .. }) => {
            JobState::QueuedBrowser
        }
        (JobState::QueuedBrowser, TransitionEvent::ClaimedBrowser) => JobState::RunningBrowser,
        (JobState::RunningBrowser, TransitionEvent::BrowserSucceeded { .. }) => JobState::Completed,
        (JobState::RunningBrowser, TransitionEvent::BrowserFailed { .. }) => {
            JobState::FailedTerminal
        }
        _ => JobState::FailedTerminal,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cloudflare_challenge_routes_to_fallback_or_browser_by_flag() {
        let ev = TransitionEvent::CloudflareChallenge {
            status: 403,
            tag: "resp:403-challenge".to_string(),
        };
        assert_eq!(
            next_state(&JobState::RunningDirect, &ev, false),
            JobState::FallbackBpk
        );
        assert_eq!(
            next_state(&JobState::RunningDirect, &ev, true),
            JobState::QueuedBrowser
        );
    }

    #[test]
    fn fallback_chain_reaches_browser_then_completed() {
        let s1 = next_state(
            &JobState::FallbackBpk,
            &TransitionEvent::FallbackBpkMissed {
                reason: "not_indexed".to_string(),
            },
            false,
        );
        assert_eq!(s1, JobState::FallbackJdihn);

        let s2 = next_state(
            &s1,
            &TransitionEvent::FallbackJdihnMissed {
                reason: "not_indexed".to_string(),
            },
            false,
        );
        assert_eq!(s2, JobState::QueuedBrowser);

        let s3 = next_state(&s2, &TransitionEvent::ClaimedBrowser, false);
        assert_eq!(s3, JobState::RunningBrowser);

        let s4 = next_state(
            &s3,
            &TransitionEvent::BrowserSucceeded {
                sha256: "abc".to_string(),
            },
            false,
        );
        assert_eq!(s4, JobState::Completed);
    }
}
