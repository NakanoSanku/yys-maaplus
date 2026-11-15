import { Card } from '@astryxdesign/core/Card';
import { consoleApi } from '../api/client';
import type { FailureReport } from '../api/types';

export interface FailureReportContentProps {
  runId: string;
  error?: string;
  failures: FailureReport[];
}

export function FailureReportContent({
  runId,
  error,
  failures,
}: FailureReportContentProps) {
  return (
    <div className="console-col" style={{ gap: 12 }}>
      {error ? <pre className="console-pre">{error}</pre> : null}

      {failures.length === 0 ? (
        <div className="console-muted">本次执行未产生 failures/ 现场报告。</div>
      ) : (
        failures.map((rep) => (
          <Card key={rep.id} variant="muted" padding={4}>
            <div className="console-col" style={{ gap: 12 }}>
              <div className="console-row-between">
                <strong>失败现场：{rep.id}</strong>
                <span className="console-mono console-muted">{rep.report_dir}</span>
              </div>

              {rep.summary_md ? (
                <div className="console-col" style={{ gap: 4 }}>
                  <strong>summary.md</strong>
                  <pre className="console-pre">{rep.summary_md}</pre>
                </div>
              ) : null}

              {Object.keys(rep.summary || {}).length > 0 ? (
                <div className="console-col" style={{ gap: 4 }}>
                  <strong>summary.json</strong>
                  <pre className="console-pre">{JSON.stringify(rep.summary, null, 2)}</pre>
                </div>
              ) : null}

              {rep.traceback ? (
                <div className="console-col" style={{ gap: 4 }}>
                  <strong>traceback.txt</strong>
                  <pre className="console-pre">{rep.traceback}</pre>
                </div>
              ) : null}

              {rep.images.length > 0 && runId ? (
                <div className="console-col" style={{ gap: 6 }}>
                  <strong>现场截图 ({rep.images.length})</strong>
                  <div className="console-asset-grid">
                    {rep.images.map((relPath) => {
                      const assetUrl = consoleApi.historyAssetUrl(runId, relPath);
                      return (
                        <a
                          key={relPath}
                          href={assetUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="console-asset-card"
                          style={{ textDecoration: 'none', color: 'inherit' }}
                        >
                          <img src={assetUrl} alt={relPath} />
                          <span className="console-mono console-muted">
                            {relPath.split('/').pop()}
                          </span>
                        </a>
                      );
                    })}
                  </div>
                </div>
              ) : null}
            </div>
          </Card>
        ))
      )}
    </div>
  );
}
