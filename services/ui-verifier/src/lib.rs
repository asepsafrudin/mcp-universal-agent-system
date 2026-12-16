//! Crate `ui-verifier`: verifikasi UI web live berbasis `chromiumoxide` untuk agent IDE.

pub mod error;
pub mod policy;
pub mod report;
pub mod scenario;
pub mod verifier;

pub use error::{ErrorResponse, VerifierError};
pub use policy::{TargetPolicy, validate_target_url};
pub use report::{InteractiveElement, UiVerificationReport};
pub use scenario::{ElementTarget, ScenarioFile, ScenarioStep, validate_scenario_steps};
pub use verifier::{LoginOptions, VerifyOptions, resolve_chrome_binary, verify_ui};
