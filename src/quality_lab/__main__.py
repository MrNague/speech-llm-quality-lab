"""CLI contract: validation succeeds with 0, processing errors return 2."""
import argparse
import json
import os
from pathlib import Path
import tempfile
from .data.validation import validate_manifest


def main():
    parser = argparse.ArgumentParser(prog='quality_lab')
    sub = parser.add_subparsers(dest='command', required=True)
    validate = sub.add_parser('validate')
    validate.add_argument('--config', required=True, type=Path)
    run = sub.add_parser('run')
    run.add_argument('--config', required=True, type=Path)
    run.add_argument('--limit', type=int)
    search = sub.add_parser('search')
    search.add_argument('question')
    search.add_argument('--passages', type=Path, default=Path('knowledge/passages.jsonl'))
    search.add_argument('--limit', type=int, default=5)
    search.add_argument('--method', choices=('bm25', 'dense', 'hybrid'), default='bm25')
    evaluate = sub.add_parser('evaluate-retrieval')
    evaluate.add_argument('--questions', type=Path, default=Path('data/questions.jsonl'))
    evaluate.add_argument('--passages', type=Path, default=Path('knowledge/passages.jsonl'))
    evaluate.add_argument('--split', choices=('dev', 'test'), default='dev',
                          help='use test only once, for the final result')
    evaluate.add_argument('--methods', nargs='+', choices=('bm25', 'dense', 'hybrid'),
                          default=['bm25', 'dense', 'hybrid'])
    evaluate.add_argument('--output', type=Path)
    answer = sub.add_parser('answer', help='answer the dev questions with the external LLM')
    answer.add_argument('--config', type=Path, default=Path('configs/answers.json'))
    answer.add_argument('--questions', type=Path, default=Path('data/questions.jsonl'))
    answer.add_argument('--passages', type=Path, default=Path('knowledge/passages.jsonl'))
    answer.add_argument('--method', choices=('bm25', 'dense', 'hybrid'), default='hybrid')
    answer.add_argument('--limit', type=int)
    answer.add_argument('--estimate', action='store_true', help='free: show the highest cost only')
    experiment = sub.add_parser('experiment', help='typed against spoken, with the three search methods')
    start = experiment.add_mutually_exclusive_group(required=True)
    start.add_argument('--asr-run', help='id of the run that transcribed the recordings')
    start.add_argument('--resume', help='id of an experiment that stopped')
    experiment.add_argument('--split', choices=('dev', 'test'), default='dev',
                            help='use test only once, for the final result')
    experiment.add_argument('--config', type=Path, default=Path('configs/answers.json'))
    experiment.add_argument('--questions', type=Path, default=Path('data/questions.jsonl'))
    experiment.add_argument('--passages', type=Path, default=Path('knowledge/passages.jsonl'))
    record = sub.add_parser('record', help='record the questions with one voice')
    record.add_argument('--speaker', required=True, help='short name, for example voix1')
    record.add_argument('--redo', help='replace one take, for example Q-001')
    record.add_argument('--questions', type=Path, default=Path('data/questions.jsonl'))
    review = sub.add_parser('review', help='check the recordings of the other voice')
    review.add_argument('--reviewer', required=True, help='short name, for example voix2')
    review.add_argument('--redo', help='check one question again, for example Q-001')
    review.add_argument('--questions', type=Path, default=Path('data/questions.jsonl'))
    args = parser.parse_args()
    try:
        if args.command == 'search':
            from .retrieval.search import run_search
            return run_search(args.question, args.passages, args.limit, args.method)
        if args.command == 'evaluate-retrieval':
            from .evaluation.retrieval import run_evaluation
            return run_evaluation(args.questions, args.passages, args.split, args.methods, args.output)
        if args.command == 'answer':
            from .generation.answers import run_answers
            return run_answers(args.config, args.questions, args.passages, args.method,
                               args.limit, args.estimate)
        if args.command == 'experiment':
            from .generation.experiment import run_experiment
            return run_experiment(args.config, args.questions, args.passages, args.split,
                                  args.asr_run, args.resume)
        if args.command in ('record', 'review'):
            from .data.recordings import run as run_recordings
            name = args.speaker if args.command == 'record' else args.reviewer
            return run_recordings(args.command, name, args.questions, args.redo)
        if args.command == 'run':
            from .runner.pilot import run_pilot
            return run_pilot(args.config, args.limit)
        config = json.loads(args.config.read_text(encoding='utf-8'))
        if not isinstance(config, dict) or config.get('schema_version') != '1.0':
            raise ValueError('Unsupported config version')
        base = args.config.resolve().parent
        result = validate_manifest(base / config['data_root'], config['manifest'])
        output = base / config['output']
        output.parent.mkdir(parents=True, exist_ok=True)
        name = None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=output.parent,delete=False) as handle:
                name = handle.name
                json.dump(result,handle,ensure_ascii=False,indent=2,allow_nan=False)
                handle.write('\n'); handle.flush(); os.fsync(handle.fileno())
            os.replace(name,output)
        finally:
            if name and os.path.exists(name): os.unlink(name)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False))
        return 0 if result['valid'] else 2
    except (OSError,ValueError,KeyError,TypeError,ImportError):
        print(json.dumps({'valid':False,'errors':[{'code':'configuration_or_io_error'}]}))
        return 2

if __name__ == '__main__':
    raise SystemExit(main())
