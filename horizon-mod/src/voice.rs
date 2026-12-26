//! Polls the Python speech server (`python_server/main.py`) for spoken commands.
use std::io::{self, Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{Receiver, channel};
use std::thread;
use std::time::Duration;

const SERVER: SocketAddr =
    SocketAddr::new(std::net::IpAddr::V4(std::net::Ipv4Addr::LOCALHOST), 8000);
const POLL: Duration = Duration::from_millis(500);
const TIMEOUT: Duration = Duration::from_secs(2);
const MAX_REPLY: u64 = 64 * 1024;

/// The polling thread; it ends once this is dropped.
pub struct Voice {
    commands: Receiver<String>,
    stop: Arc<AtomicBool>,
}

impl Voice {
    pub fn start() -> io::Result<Self> {
        let (sender, commands) = channel();
        let stop = Arc::new(AtomicBool::new(false));
        let stopped = stop.clone();
        thread::Builder::new()
            .name("mcai-voice".into())
            .spawn(move || {
                while !stopped.load(Ordering::Relaxed) {
                    // A server that isn't running is the normal case: chat still works without it.
                    if let Ok(Some(command)) = poll(SERVER)
                        && sender.send(command).is_err()
                    {
                        break;
                    }
                    thread::sleep(POLL);
                }
            })?;
        Ok(Self { commands, stop })
    }

    pub fn next(&self) -> Option<String> {
        self.commands.try_recv().ok()
    }
}

impl Drop for Voice {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

fn poll(server: SocketAddr) -> io::Result<Option<String>> {
    let mut stream = TcpStream::connect_timeout(&server, TIMEOUT)?;
    stream.set_read_timeout(Some(TIMEOUT))?;
    stream.set_write_timeout(Some(TIMEOUT))?;
    stream.write_all(
        b"GET /get_command HTTP/1.1\r\nHost: localhost:8000\r\nConnection: close\r\n\r\n",
    )?;
    let mut reply = Vec::new();
    stream.take(MAX_REPLY).read_to_end(&mut reply)?;
    Ok(command_in(&String::from_utf8_lossy(&reply)))
}

/// The nonempty `command` string of a 200 reply. The server only sends the resolver's fixed intents,
/// so a value with escapes is not a command.
fn command_in(reply: &str) -> Option<String> {
    let (head, body) = reply.split_once("\r\n\r\n")?;
    if head.split_whitespace().nth(1) != Some("200") {
        return None;
    }
    let (_, rest) = body.split_once("\"command\"")?;
    let value = rest
        .trim_start()
        .strip_prefix(':')?
        .trim_start()
        .strip_prefix('"')?;
    let (command, _) = value.split_once('"')?;
    (!command.is_empty() && !command.contains('\\')).then(|| command.to_owned())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;

    #[test]
    fn reads_the_command_from_a_reply() {
        let ok =
            |body: &str| format!("HTTP/1.1 200 OK\r\ncontent-type: application/json\r\n\r\n{body}");
        assert_eq!(
            command_in(&ok(r#"{"command":"job miner"}"#)).as_deref(),
            Some("job miner")
        );
        assert_eq!(
            command_in(&ok(r#"{ "command" : "stay" }"#)).as_deref(),
            Some("stay")
        );
        assert_eq!(command_in(&ok(r#"{"command":""}"#)), None);
        assert_eq!(command_in(&ok(r#"{"command":null}"#)), None);
        assert_eq!(command_in(&ok("{}")), None);
        assert_eq!(
            command_in("HTTP/1.1 500 Oops\r\n\r\n{\"command\":\"stay\"}"),
            None
        );
        assert_eq!(command_in("junk"), None);
    }

    #[test]
    fn polls_a_real_socket() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            let mut request = [0; 512];
            let read = stream.read(&mut request).unwrap();
            assert!(request[..read].starts_with(b"GET /get_command "));
            let body = r#"{"command":"follow"}"#;
            write!(
                stream,
                "HTTP/1.1 200 OK\r\ncontent-length: {}\r\n\r\n{body}",
                body.len()
            )
            .unwrap();
        });
        assert_eq!(poll(address).unwrap().as_deref(), Some("follow"));
        server.join().unwrap();
        assert!(poll(address).is_err());
    }
}
