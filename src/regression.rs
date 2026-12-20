#[test]
fn reject_duplicate_prompt() {
    for args in [vec!["A","-p","B"],vec!["A","--prompt","B"],vec!["-p","A","B"],
                 vec!["-p","A","--prompt","B"],vec!["--prompt","A","-p","B"]] {
        let mut prompt = None;
        let argv = args.iter().map(|s| s.to_string()).collect::<Vec<_>>();
        assert!(matches!(parse_run_opts(&argv, &mut prompt), Err(CliError::Usage(_))), "{args:?}");
        assert_eq!(prompt.as_deref(), Some("A"));
    }
}

#[test]
fn valid_single_prompt() {
    for args in [vec!["A"],vec!["-p","A"],vec!["--prompt","A"]] {
        let mut prompt = None;
        let argv = args.iter().map(|s| s.to_string()).collect::<Vec<_>>();
        parse_run_opts(&argv, &mut prompt).unwrap();
        assert_eq!(prompt.as_deref(), Some("A"));
    }
    assert!(parse_run_opts(&["-p".into()], &mut None).is_err());
}
