// Private driver for the functions preceding the CLI in the verified
// sport_template_review.mjs. Do not run its full coverage-atp inventory.
{
  const {roster, profiles, calendar, slams} = JSON.parse(readFileSync(0, 'utf8'))
  const editions = roster.map(row => {
    const ordinary = row.year === 2000 && row.category !== 'atp_finals' && row.category !== 'grand_slam'
    const checked = row.category === 'grand_slam' ||
      (ordinary && Object.hasOwn(profiles, row.id.slice('atp_2000_'.length) + '.md'))
    return checked ? {...row, profile:'reported_present'} : row
  })
  // The caller has separately verified the eight exact Slam source pairs.
  // Neither the two-season pressure nor any provisional sample proportion
  // is a substitute for the original 27-year coverage denominator.
  const context = {
    editions,
    calendar_pressure:calendarPressure(editions, calendar, slams),
    slam_tier_study:slamTierStudy(editions),
  }
  const original = openingReview(context, name => profiles[name], sha256,
    (study, files) => auditOpeningSourceEvidence(study, files, calendar, PINS.inputs[0],
      sha256, fingerprint, publishedDay))
  process.stdout.write(JSON.stringify({
    index:fingerprint(original.size_review, sha256),
    study:original.component_review,
    sources:original.source_evidence_review,
  }))
}
