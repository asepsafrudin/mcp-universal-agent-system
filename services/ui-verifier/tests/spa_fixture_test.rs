//! Uji integrasi end-to-end `ui-verifier` terhadap fixture SPA HTML lokal.

use std::path::PathBuf;

use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;
use ui_verifier::{ElementTarget, ScenarioStep, TargetPolicy, VerifyOptions, verify_ui};

fn find_test_chrome() -> Option<PathBuf> {
    let playwright_bin =
        PathBuf::from("/home/aseps/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome");
    if playwright_bin.is_file() {
        return Some(playwright_bin);
    }
    ui_verifier::resolve_chrome_binary(None).ok()
}

async fn start_fixture_server() -> (String, tokio::task::JoinHandle<()>) {
    let listener = TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind local fixture server");
    let addr = listener.local_addr().expect("local addr");
    let url = format!("http://{addr}/");

    let html = r#"<!doctype html>
<html>
<head><title>Fixture SPA</title></head>
<body>
  <button style="display:none" data-testid="hidden-btn">Tersembunyi</button>
  <button aria-label="Ikon Agents" data-testid="agents-btn" onclick="document.getElementById('panel').style.display='block'">
    <svg width="16" height="16"></svg>
  </button>
  <button>Duplikat</button>
  <button>Duplikat</button>
  <div id="panel" style="display:none">
    <span data-testid="tool-badge">baca_halaman_web</span>
  </div>
</body>
</html>"#;

    let handle = tokio::spawn(async move {
        for _ in 0..8 {
            if let Ok((mut stream, _)) = listener.accept().await {
                let mut buf = [0u8; 1024];
                let _ = stream.read(&mut buf).await;
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    html.len(),
                    html
                );
                let _ = stream.write_all(resp.as_bytes()).await;
                let _ = stream.shutdown().await;
            }
        }
    });

    (url, handle)
}

#[tokio::test]
async fn verifies_spa_visibility_click_and_assertions_end_to_end() {
    let Some(chrome_bin) = find_test_chrome() else {
        return;
    };
    let (url, server) = start_fixture_server().await;

    let mut opts = VerifyOptions::new(&url);
    opts.policy = TargetPolicy::AllowLoopbackUi;
    opts.chrome_path = Some(chrome_bin.clone());
    opts.wait_ms = 200;
    opts.scenario_steps = vec![
        ScenarioStep::Click {
            target: ElementTarget {
                test_id: Some("agents-btn".to_string()),
                aria_label: None,
                selector: None,
                text: None,
            },
            timeout_secs: Some(5),
        },
        ScenarioStep::AssertVisible {
            target: ElementTarget {
                test_id: Some("tool-badge".to_string()),
                aria_label: None,
                selector: None,
                text: None,
            },
        },
        ScenarioStep::AssertText {
            contains: "baca_halaman_web".to_string(),
        },
    ];

    let report = verify_ui(opts).await.expect("verify_ui succeeds");
    assert!(report.ok);
    assert!(report.failed_assertions.is_empty());
    // Elemen tersembunyi (display:none) tidak boleh masuk ke snapshot elements
    assert!(
        !report
            .elements
            .iter()
            .any(|el| el.data_testid.as_deref() == Some("hidden-btn"))
    );
    assert!(
        report
            .elements
            .iter()
            .any(|el| el.aria_label.as_deref() == Some("Ikon Agents"))
    );

    // Uji fail-closed saat selector cocok dengan > 1 elemen ("Duplikat")
    let mut ambig_opts = VerifyOptions::new(&url);
    ambig_opts.policy = TargetPolicy::AllowLoopbackUi;
    ambig_opts.chrome_path = Some(chrome_bin);
    ambig_opts.wait_ms = 200;
    ambig_opts.scenario_steps = vec![ScenarioStep::Click {
        target: ElementTarget {
            test_id: None,
            aria_label: None,
            selector: None,
            text: Some("Duplikat".to_string()),
        },
        timeout_secs: Some(3),
    }];
    let ambig_res = verify_ui(ambig_opts).await;
    assert!(ambig_res.is_err());

    server.abort();
}
