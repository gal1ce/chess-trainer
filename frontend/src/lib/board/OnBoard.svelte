<script lang="ts">
  import { stage, type StageProps } from '../stage.svelte'

  /** Puts a position (and its arrows, players, win bar) on the shell's board while this is mounted.
   *  The newest one mounted owns the board, so a page that is fading out can no longer change it. */
  const props: StageProps = $props()
  const me = Symbol()
  stage.owner = me
  $effect.pre(() => {
    const next = { ...props }
    if (stage.owner === me) stage.p = next
  })
</script>
